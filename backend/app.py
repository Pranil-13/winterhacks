"""WinterDrop API. Pledges are reservations, never a clinical eligibility decision."""
import json, math, os, re, uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import ClientError

REGION = os.environ.get('AWS_REGION') or os.environ.get('SNS_REGION')
D = boto3.resource('dynamodb', region_name=REGION)
donors = D.Table(os.environ['DONORS_TABLE'])
requests = D.Table(os.environ['REQUESTS_TABLE'])
reservations = D.Table(os.environ['RESERVATIONS_TABLE'])
sns = boto3.client('sns', region_name=REGION)
BLOOD_GROUPS = {'O+','O-','A+','A-','B+','B-','AB+','AB-'}
E164 = re.compile(r'^\+[1-9]\d{7,14}$')


def now(): return datetime.now(timezone.utc)
def iso(dt): return dt.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z')
def dec(v): return Decimal(str(v))
def decimal_default(v):
    if isinstance(v, Decimal): return int(v) if v % 1 == 0 else float(v)
    raise TypeError(f'Cannot JSON encode {type(v)}')
def response(code, body):
    return {'statusCode': code, 'headers': {'Content-Type':'application/json','Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Content-Type,Authorization','Access-Control-Allow-Methods':'GET,POST,OPTIONS'}, 'body': json.dumps(body, default=decimal_default)}
def body_of(event):
    try: return json.loads(event.get('body') or '{}')
    except (TypeError, ValueError): return {}
def identity(event):
    auth = event.get('requestContext',{}).get('authorizer',{})
    claims = auth.get('claims') or auth.get('jwt',{}).get('claims') or {}
    raw = claims.get('cognito:groups', [])
    groups = raw if isinstance(raw, list) else [x for x in str(raw).split(',') if x]
    return claims.get('sub'), groups, claims

def require(event, role=None):
    uid, groups, claims = identity(event)
    if not uid: raise PermissionError('Authentication required')
    if role and role not in groups: raise PermissionError('Insufficient permissions')
    return uid, groups, claims

def distance_km(lat1, lon1, lat2, lon2):
    r=6371.0
    p1,p2=math.radians(float(lat1)),math.radians(float(lat2))
    dp=math.radians(float(lat2)-float(lat1)); dl=math.radians(float(lon2)-float(lon1))
    a=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*r*math.asin(min(1, math.sqrt(a)))

def valid_coords(lat, lon):
    try: return math.isfinite(float(lat)) and math.isfinite(float(lon)) and -90 <= float(lat) <= 90 and -180 <= float(lon) <= 180
    except (TypeError, ValueError): return False

def get_path(event): return event.get('path','/').rstrip('/') or '/'
def paginate_query(table, **kwargs):
    items=[]; key=None
    while True:
        args=dict(kwargs)
        if key: args['ExclusiveStartKey']=key
        page=table.query(**args); items.extend(page.get('Items',[])); key=page.get('LastEvaluatedKey')
        if not key: break
    return items

def paginate_scan(table, **kwargs):
    items=[]; key=None
    while True:
        args=dict(kwargs)
        if key: args['ExclusiveStartKey']=key
        page=table.scan(**args); items.extend(page.get('Items',[])); key=page.get('LastEvaluatedKey')
        if not key: break
    return items

def public_request(item):
    # Never expose precise bank coordinates or internal ownership identifiers.
    fields=('requestId','bloodGroup','unitsRequired','unitsPledged','unitsConfirmed','hospital','bankName','radiusKm','status','createdAt','expiresAt')
    return {k:item[k] for k in fields if k in item}

def handler(event, context):
    if event.get('httpMethod') == 'OPTIONS': return response(200, {'ok':True})
    try:
        method=event.get('httpMethod','GET').upper(); path=get_path(event); b=body_of(event)
        if path == '/health' and method == 'GET': return response(200, {'ok':True,'service':'WinterDrop'})

        if path == '/donors/me' and method == 'GET':
            uid,_,_=require(event); item=donors.get_item(Key={'userId':uid}).get('Item')
            return response(200, item or {})

        if path == '/donors' and method == 'POST':
            uid,_,_=require(event); group=b.get('bloodGroup'); lat=b.get('latitude'); lon=b.get('longitude')
            if group not in BLOOD_GROUPS or not valid_coords(lat,lon): return response(400, {'error':'Valid bloodGroup, latitude and longitude are required'})
            phone=str(b.get('phone','')).strip()
            if phone and not E164.fullmatch(phone): return response(400, {'error':'Phone must use E.164 format, for example +919876543210'})
            consent=bool(b.get('consentSms',False))
            if consent and not phone: return response(400, {'error':'A valid phone number is required for SMS consent'})
            old=donors.get_item(Key={'userId':uid}).get('Item',{})
            item={'userId':uid,'bloodGroup':group,'latitude':dec(lat),'longitude':dec(lon),'available':bool(b.get('available',True)),'consentSms':consent,'phone':phone,'consentUpdatedAt':iso(now()),'consentTextVersion':'winterdrop-sms-consent-v1','createdAt':old.get('createdAt',iso(now())),'updatedAt':iso(now())}
            donors.put_item(Item=item)
            return response(200, {'message':'Donor profile saved','donor':item})

        if path == '/requests' and method == 'GET':
            uid,_,_=require(event)
            donor=donors.get_item(Key={'userId':uid}).get('Item')
            result=paginate_query(requests, IndexName='StatusCreatedIndex', KeyConditionExpression=Key('status').eq('OPEN'), ScanIndexForward=False)
            visible=[]
            for item in result:
                if item.get('expiresAt','') <= iso(now()) or int(item.get('unitsPledged',0)) >= int(item.get('unitsRequired',1)): continue
                if donor and donor.get('available') and donor.get('bloodGroup') == item.get('bloodGroup'):
                    if distance_km(donor['latitude'],donor['longitude'],item['latitude'],item['longitude']) <= float(item.get('radiusKm',5)):
                        visible.append(public_request(item))
                elif not donor:
                    # New accounts see only public, non-sensitive request summaries until onboarding.
                    visible.append(public_request(item))
            return response(200, {'requests':visible})

        if path == '/banks/requests' and method == 'GET':
            uid,_,_=require(event,'BLOOD_BANKS')
            result=paginate_scan(requests, FilterExpression=Attr('bankUserId').eq(uid))
            return response(200, {'requests':result})

        if path == '/requests' and method == 'POST':
            uid,_,_=require(event,'BLOOD_BANKS')
            group=b.get('bloodGroup'); lat=b.get('latitude'); lon=b.get('longitude')
            try: units=int(b.get('unitsRequired',0)); hours=int(b.get('hoursOpen',24)); radius=float(b.get('radiusKm',5))
            except (TypeError,ValueError): return response(400, {'error':'unitsRequired, hoursOpen and radiusKm must be numeric'})
            if group not in BLOOD_GROUPS or not 1 <= units <= 50 or not valid_coords(lat,lon): return response(400, {'error':'Valid bloodGroup, unitsRequired (1-50), latitude and longitude are required'})
            if not 1 <= hours <= 24 or not 1 <= radius <= 25: return response(400, {'error':'hoursOpen must be 1-24 and radiusKm must be 1-25'})
            created=now(); expiry=created+timedelta(hours=hours); rid=str(uuid.uuid4())
            item={'requestId':rid,'bankUserId':uid,'bankName':str(b.get('bankName','Verified blood bank'))[:100],'hospital':str(b.get('hospital',''))[:120],'bloodGroup':group,'unitsRequired':units,'unitsPledged':0,'unitsConfirmed':0,'latitude':dec(lat),'longitude':dec(lon),'radiusKm':dec(radius),'status':'OPEN','createdAt':iso(created),'expiresAt':iso(expiry),'expiresEpoch':int(expiry.timestamp())}
            requests.put_item(Item=item, ConditionExpression='attribute_not_exists(requestId)')
            notify_matches(item)
            return response(201, {'request':public_request(item),'message':'Request created. Notifications are best-effort and consent-gated.'})

        if path.startswith('/requests/') and path.endswith('/claim') and method == 'POST':
            uid,_,_=require(event); rid=path.split('/')[-2]
            req=requests.get_item(Key={'requestId':rid}).get('Item')
            if not req: return response(404, {'error':'Request not found'})
            donor=donors.get_item(Key={'userId':uid}).get('Item')
            if not donor: return response(400, {'error':'Complete your donor profile first'})
            if donor.get('bloodGroup') != req.get('bloodGroup'): return response(403, {'error':'This request is not an exact blood-group match'})
            if not donor.get('available',False): return response(403, {'error':'Your donor availability is turned off'})
            km=distance_km(donor['latitude'],donor['longitude'],req['latitude'],req['longitude'])
            if km > float(req.get('radiusKm',5)): return response(403, {'error':'You are outside the request radius'})
            slot=str(b.get('slotTime') or iso(now()+timedelta(hours=1)))
            try:
                slot_dt=datetime.fromisoformat(slot.replace('Z','+00:00'))
                if slot_dt.tzinfo is None or slot_dt < now() or slot_dt > datetime.fromisoformat(req['expiresAt'].replace('Z','+00:00')): raise ValueError()
                slot=iso(slot_dt)
            except (TypeError,ValueError): return response(400, {'error':'slotTime must be a future ISO-8601 timestamp before request expiry'})
            try:
                D.meta.client.transact_write_items(TransactItems=[
                    {'Put': {'TableName':reservations.name,'Item':{'requestId':{'S':rid},'donorId':{'S':uid},'status':{'S':'PLEDGED'},'slotTime':{'S':slot},'createdAt':{'S':iso(now())},'distanceKm':{'N':str(round(km,2))}},'ConditionExpression':'attribute_not_exists(requestId) AND attribute_not_exists(donorId)'}},
                    {'Update': {'TableName':requests.name,'Key':{'requestId':{'S':rid}},'UpdateExpression':'SET unitsPledged = if_not_exists(unitsPledged,:zero) + :one','ConditionExpression':'#s = :open AND expiresAt > :now AND unitsPledged < unitsRequired','ExpressionAttributeNames':{'#s':'status'},'ExpressionAttributeValues':{':zero':{'N':'0'},':one':{'N':'1'},':open':{'S':'OPEN'},':now':{'S':iso(now())}}}}
                ])
            except ClientError as e:
                if e.response['Error']['Code'] in ('TransactionCanceledException','ConditionalCheckFailedException'):
                    return response(409, {'error':'Already pledged, request filled, expired, or no longer open'})
                raise
            latest=requests.get_item(Key={'requestId':rid}).get('Item',{})
            if int(latest.get('unitsPledged',0)) >= int(latest.get('unitsRequired',1)):
                try: requests.update_item(Key={'requestId':rid},UpdateExpression='SET #s=:filled',ConditionExpression='unitsPledged >= unitsRequired AND #s=:open',ExpressionAttributeNames={'#s':'status'},ExpressionAttributeValues={':filled':'FILLED',':open':'OPEN'})
                except ClientError: pass
            return response(201, {'message':'Donation slot pledged; this is not confirmation of donation','reservation':{'requestId':rid,'donorId':uid,'slotTime':slot},'unitsPledged':int(latest.get('unitsPledged',0))})

        if path.startswith('/requests/') and path.endswith('/cancel') and method == 'POST':
            uid,_,_=require(event); rid=path.split('/')[-2]
            try:
                D.meta.client.transact_write_items(TransactItems=[
                    {'Update':{'TableName':reservations.name,'Key':{'requestId':{'S':rid},'donorId':{'S':uid}},'UpdateExpression':'SET #s=:cancelled, cancelledAt=:at','ConditionExpression':'#s=:pledged','ExpressionAttributeNames':{'#s':'status'},'ExpressionAttributeValues':{':cancelled':{'S':'CANCELLED'},':pledged':{'S':'PLEDGED'},':at':{'S':iso(now())}}}},
                    {'Update':{'TableName':requests.name,'Key':{'requestId':{'S':rid}},'UpdateExpression':'SET unitsPledged=unitsPledged-:one, #s=:open','ConditionExpression':'unitsPledged >= :one AND expiresAt > :now AND (#s=:open OR #s=:filled)','ExpressionAttributeNames':{'#s':'status'},'ExpressionAttributeValues':{':one':{'N':'1'},':open':{'S':'OPEN'},':filled':{'S':'FILLED'},':now':{'S':iso(now())}}}}
                ])
            except ClientError as e:
                if e.response['Error']['Code'] in ('TransactionCanceledException','ConditionalCheckFailedException'): return response(409, {'error':'No cancellable pledge found'})
                raise
            return response(200, {'message':'Pledge cancelled; capacity is available again if the request has not expired'})

        if path.startswith('/requests/') and path.endswith('/confirm') and method == 'POST':
            uid,_,_=require(event,'BLOOD_BANKS'); rid=path.split('/')[-2]; donor_id=b.get('donorId')
            if not donor_id: return response(400, {'error':'donorId is required'})
            try:
                D.meta.client.transact_write_items(TransactItems=[
                    {'Update':{'TableName':reservations.name,'Key':{'requestId':{'S':rid},'donorId':{'S':str(donor_id)}},'UpdateExpression':'SET #s=:confirmed, confirmedAt=:at','ConditionExpression':'#s=:pledged','ExpressionAttributeNames':{'#s':'status'},'ExpressionAttributeValues':{':confirmed':{'S':'CONFIRMED'},':pledged':{'S':'PLEDGED'},':at':{'S':iso(now())}}}},
                    {'Update':{'TableName':requests.name,'Key':{'requestId':{'S':rid}},'UpdateExpression':'SET unitsConfirmed=if_not_exists(unitsConfirmed,:zero)+:one','ConditionExpression':'bankUserId=:uid AND unitsConfirmed < unitsPledged','ExpressionAttributeValues':{':zero':{'N':'0'},':one':{'N':'1'},':uid':{'S':uid}}}}
                ])
            except ClientError as e:
                if e.response['Error']['Code'] in ('TransactionCanceledException','ConditionalCheckFailedException'): return response(409, {'error':'Reservation is not confirmable or this request belongs to another bank'})
                raise
            return response(200, {'message':'Donation confirmation recorded by blood bank'})

        if path.startswith('/requests/') and method == 'GET':
            uid,groups,_=require(event); rid=path.split('/')[-1]; req=requests.get_item(Key={'requestId':rid}).get('Item')
            if not req: return response(404, {'error':'Not found'})
            if 'BLOOD_BANKS' in groups and req.get('bankUserId') == uid:
                rs=paginate_query(reservations, KeyConditionExpression=Key('requestId').eq(rid))
                return response(200, {'request':req,'reservations':rs})
            own=reservations.get_item(Key={'requestId':rid,'donorId':uid}).get('Item')
            return response(200, {'request':public_request(req),'myReservation':own})

        return response(404, {'error':'Route not found'})
    except PermissionError as e: return response(401 if str(e)=='Authentication required' else 403, {'error':str(e)})
    except (ValueError, TypeError, KeyError) as e: return response(400, {'error':'Invalid request data','detail':str(e)})
    except ClientError as e:
        print('AWS error:',e.response.get('Error',{}).get('Code'),e.response.get('Error',{}).get('Message'))
        return response(500, {'error':'AWS operation failed','detail':e.response.get('Error',{}).get('Code','Unknown')})
    except Exception as e:
        print('Unhandled error:',repr(e)); return response(500, {'error':'Internal server error'})

def notify_matches(req):
    """Best-effort SMS fan-out; paginates the blood-group index and never blocks request creation."""
    try:
        donors_found=paginate_query(donors, IndexName='BloodGroupIndex', KeyConditionExpression=Key('bloodGroup').eq(req['bloodGroup']))
        for d in donors_found:
            if not d.get('available') or not d.get('consentSms') or not d.get('phone'): continue
            if not E164.fullmatch(d['phone']): continue
            if distance_km(d['latitude'],d['longitude'],req['latitude'],req['longitude']) > float(req['radiusKm']): continue
            try:
                sns.publish(PhoneNumber=d['phone'],Message=f"WinterDrop: {req['bloodGroup']} blood request near {req.get('hospital') or req.get('bankName')}. {req['unitsRequired']} unit(s) requested. Sign in to WinterDrop to view details and pledge. Reply STOP to opt out where supported.")
            except Exception as e: print('SNS delivery failed for donor',d.get('userId'),repr(e))
    except Exception as e: print('Notification matching failed:',repr(e))

def expire_handler(event, context):
    cutoff=iso(now()); expired=0
    # Paginate the complete OPEN partition; each update is conditional to avoid racing with claims.
    key=None
    while True:
        args={'IndexName':'StatusCreatedIndex','KeyConditionExpression':Key('status').eq('OPEN')}
        if key: args['ExclusiveStartKey']=key
        page=requests.query(**args)
        for item in page.get('Items',[]):
            if item.get('expiresAt','') <= cutoff:
                try:
                    requests.update_item(Key={'requestId':item['requestId']},UpdateExpression='SET #s=:expired',ConditionExpression='#s=:open AND expiresAt <= :now',ExpressionAttributeNames={'#s':'status'},ExpressionAttributeValues={':expired':'EXPIRED',':open':'OPEN',':now':cutoff}); expired+=1
                except ClientError: pass
        key=page.get('LastEvaluatedKey')
        if not key: break
    print('Expired requests:',expired)
    return {'expired':expired}
