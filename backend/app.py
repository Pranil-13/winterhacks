<<<<<<< HEAD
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
=======
"""WinterDrop API for the AWS SAM deployment.

Pledges are reservations, not medical eligibility decisions or confirmed donations.
Blood-bank staff remain responsible for clinical screening and donation confirmation.
"""
from __future__ import annotations

import base64
import json
import math
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import PurePosixPath
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

REGION = os.environ.get("AWS_REGION") or os.environ.get("SNS_REGION") or "ap-south-1"
DONORS_TABLE_NAME = os.environ.get("DONORS_TABLE", "winterdrop-donors")
REQUESTS_TABLE_NAME = os.environ.get("REQUESTS_TABLE", "winterdrop-requests")
RESERVATIONS_TABLE_NAME = os.environ.get("RESERVATIONS_TABLE", "winterdrop-reservations")
BANK_APPLICATIONS_TABLE_NAME = os.environ.get("BANK_APPLICATIONS_TABLE", "winterdrop-bank-applications")
NOTIFICATIONS_TABLE_NAME = os.environ.get("NOTIFICATIONS_TABLE", "winterdrop-notifications")
RESPONSES_TABLE_NAME = os.environ.get("RESPONSES_TABLE", "winterdrop-request-responses")
LAB_VISITS_TABLE_NAME = os.environ.get("LAB_VISITS_TABLE", "winterdrop-lab-visits")
BANK_DOCUMENTS_BUCKET = os.environ.get("BANK_DOCUMENTS_BUCKET", "")
USER_POOL_ID = os.environ.get("USER_POOL_ID", "")
NOTIFICATION_QUEUE_URL = os.environ.get("NOTIFICATION_QUEUE_URL", "")
ENABLE_SMS = os.environ.get("ENABLE_SMS", "false").lower() == "true"
ALLOWED_ORIGINS = {
    value.strip()
    for value in os.environ.get(
        "ALLOWED_ORIGINS",
        "https://d2f86xionti4tm.cloudfront.net,http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if value.strip()
}

DYNAMODB = boto3.resource("dynamodb", region_name=REGION)
DONORS = DYNAMODB.Table(DONORS_TABLE_NAME)
REQUESTS = DYNAMODB.Table(REQUESTS_TABLE_NAME)
RESERVATIONS = DYNAMODB.Table(RESERVATIONS_TABLE_NAME)
BANK_APPLICATIONS = DYNAMODB.Table(BANK_APPLICATIONS_TABLE_NAME)
NOTIFICATIONS = DYNAMODB.Table(NOTIFICATIONS_TABLE_NAME)
RESPONSES = DYNAMODB.Table(RESPONSES_TABLE_NAME)
LAB_VISITS = DYNAMODB.Table(LAB_VISITS_TABLE_NAME)
S3 = boto3.client("s3", region_name=REGION)
SNS = boto3.client("sns", region_name=REGION)
SQS = boto3.client("sqs", region_name=REGION)
COGNITO = boto3.client("cognito-idp", region_name=REGION)

BLOOD_GROUPS = {"O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"}
E164 = re.compile(r"^\+[1-9]\d{7,14}$")
APPLICATION_FILE_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024
GENDERS = {"WOMAN", "MAN", "NON_BINARY", "PREFER_NOT_TO_SAY", "OTHER"}
VISIT_TYPES = {"HOME_SAMPLE_COLLECTION", "BLOOD_CENTRE_APPOINTMENT", "HOSPITAL_COORDINATION"}
VISIT_WINDOWS = {"08:00-11:00", "11:00-14:00", "14:00-17:00", "17:00-20:00"}


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def decimal_value(value: Any) -> Decimal:
    return Decimal(str(value))


def json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    raise TypeError(f"Cannot JSON encode {type(value).__name__}")


def response(status_code: int, payload: Any, event: dict | None = None) -> dict:
    request_headers = (event or {}).get("headers") or {}
    origin = request_headers.get("origin") or request_headers.get("Origin")
    # Never reflect arbitrary origins. Browsers will block a response whose origin
    # is not explicitly allowlisted.
    allow_origin = "*" if "*" in ALLOWED_ORIGINS else (origin if origin in ALLOWED_ORIGINS else "null")
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": allow_origin,
            "Vary": "Origin",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
        },
        "body": json.dumps(payload, default=json_default),
    }


def body_of(event: dict) -> dict:
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError, UnicodeDecodeError):
        raise ValueError("Request body must be valid JSON")
    if not isinstance(parsed, dict):
        raise ValueError("Request body must be a JSON object")
    return parsed


def identity(event: dict) -> tuple[str | None, list[str], dict]:
    context = event.get("requestContext", {})
    authorizer = context.get("authorizer", {})
    claims = authorizer.get("claims") or authorizer.get("jwt", {}).get("claims") or {}
    raw_groups = claims.get("cognito:groups", [])
    if isinstance(raw_groups, list):
        groups = raw_groups
    elif isinstance(raw_groups, str):
        groups = [item for item in raw_groups.split(",") if item]
    else:
        groups = []
    return claims.get("sub"), groups, claims


def require(event: dict, role: str | None = None) -> tuple[str, list[str], dict]:
    user_id, groups, claims = identity(event)
    if not user_id:
        raise PermissionError("Authentication required")
    if role and role not in groups:
        raise PermissionError(f"This action requires the {role} role")
    return user_id, groups, claims


def get_path(event: dict) -> str:
    path = event.get("path") or event.get("rawPath") or "/"
    return path.rstrip("/") or "/"


def get_method(event: dict) -> str:
    return (event.get("httpMethod") or event.get("requestContext", {}).get("http", {}).get("method") or "GET").upper()


def paginate_query(table, **kwargs) -> list[dict]:
    items: list[dict] = []
    last_key = None
    while True:
        arguments = dict(kwargs)
        if last_key:
            arguments["ExclusiveStartKey"] = last_key
        page = table.query(**arguments)
        items.extend(page.get("Items", []))
        last_key = page.get("LastEvaluatedKey")
        if not last_key:
            return items


def distance_km(lat1: Any, lon1: Any, lat2: Any, lon2: Any) -> float:
    earth_radius_km = 6371.0088
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    delta_lat = math.radians(float(lat2) - float(lat1))
    delta_lon = math.radians(float(lon2) - float(lon1))
    value = math.sin(delta_lat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(delta_lon / 2) ** 2
    return 2 * earth_radius_km * math.asin(min(1.0, math.sqrt(value)))


def valid_coords(latitude: Any, longitude: Any) -> bool:
    try:
        lat, lon = float(latitude), float(longitude)
        return math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180
    except (TypeError, ValueError):
        return False


def bounded_int(value: Any, minimum: int, maximum: int, label: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a whole number")
    number = float(value)
    if not math.isfinite(number) or not number.is_integer() or not minimum <= int(number) <= maximum:
        raise ValueError(f"{label} must be a whole number between {minimum} and {maximum}")
    return int(number)


def public_request(item: dict | None) -> dict | None:
    if not item:
        return None
    # Do not expose bank coordinates or internal owner IDs in public request feeds.
    fields = (
        "requestId", "bloodGroup", "unitsRequired", "unitsPledged", "unitsConfirmed",
        "acceptedCount", "hospital", "bankName", "city", "state", "postalCode",
        "urgency", "recipientAge", "requestType", "notes", "status", "createdAt", "expiresAt",
    )
    return {key: item[key] for key in fields if key in item}


def public_application(item: dict) -> dict:
    fields = (
        "applicationId", "bankName", "registrationNumber", "address", "contactPhone",
        "status", "createdAt", "reviewedAt", "reviewedBy", "reviewNote",
    )
    return {key: item[key] for key in fields if key in item}


def request_notification(req: dict) -> bool:
    if not NOTIFICATION_QUEUE_URL:
        print("Notification queue is not configured; request was created without SMS fan-out")
        return False
    try:
        SQS.send_message(
            QueueUrl=NOTIFICATION_QUEUE_URL,
            MessageBody=json.dumps({"requestId": req["requestId"]}),
        )
        return True
    except Exception as error:  # request creation must not fail because notifications are down
        print("Could not enqueue notification event:", repr(error))
        return False


def notify_matches(req: dict) -> int:
    """Create idempotent in-app alerts for matching donors; send SMS only when enabled and consented."""
    if (
        req.get("status") != "OPEN"
        or req.get("expiresAt", "") <= iso(now())
        or int(req.get("unitsPledged", 0)) >= int(req.get("unitsRequired", 1))
    ):
        return 0

    donors_found = paginate_query(
        DONORS,
        IndexName="BloodGroupIndex",
        KeyConditionExpression=Key("bloodGroup").eq(req["bloodGroup"]),
    )
    created_notifications = 0
    owner_id = request_owner(req)
    for donor in donors_found:
        if donor.get("userId") == owner_id:
            continue
        if not donor.get("available") or not donor.get("canDonate", True):
            continue
        km = None
        if req.get("locationKey") and donor.get("locationKey"):
            if donor.get("locationKey") != req.get("locationKey"):
                continue
        elif valid_coords(donor.get("latitude"), donor.get("longitude")) and valid_coords(req.get("latitude"), req.get("longitude")):
            km = distance_km(donor["latitude"], donor["longitude"], req["latitude"], req["longitude"])
            if km > float(req.get("radiusKm", 5)):
                continue
        else:
            continue

        # Deterministic key makes SQS retries idempotent for a request/donor pair.
        notification_id = f"{req['requestId']}--{donor['userId']}"
        created_now = False
        try:
            NOTIFICATIONS.put_item(
                Item={
                    "notificationId": notification_id,
                    "donorId": donor["userId"],
                    "requestId": req["requestId"],
                    "bloodGroup": req["bloodGroup"],
                    "bankName": req.get("hospital") or req.get("bankName", "Verified blood bank"),
                    "distanceKm": decimal_value(round(km, 2)) if km is not None else Decimal("0"),
                    "createdAt": iso(now()),
                    "userId": donor["userId"],
                    "notificationType": "NEW_REQUEST",
                    "title": "A nearby blood request needs help",
                    "message": f"A {req['bloodGroup']} blood request was created in your PIN code and city.",
                    "status": "UNREAD",
                },
                ConditionExpression="attribute_not_exists(notificationId)",
            )
            created_now = True
            created_notifications += 1
        except ClientError as error:
            # SQS is at-least-once. If this notification already exists, do not
            # send another SMS when the same message is retried.
            if error.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
                raise

        if created_now and ENABLE_SMS and donor.get("consentSms") and donor.get("phone") and E164.fullmatch(str(donor["phone"])):
            try:
                SNS.publish(
                    PhoneNumber=donor["phone"],
                    Message=(
                        f"WinterDrop: an urgent {req['bloodGroup']} request is available near "
                        f"{req.get('hospital') or req.get('bankName')}. Sign in to view details and pledge. "
                        "Manage alert consent in your WinterDrop profile."
                    ),
                )
            except Exception as error:
                # SMS is a secondary delivery channel; the in-app notification remains available.
                print("SMS publish failed for donor", donor.get("userId"), repr(error))

    print("In-app notifications created:", created_notifications)
    return created_notifications


def clean_address(value: Any) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Enter your address using the address fields")
    def field(name: str, limit: int, required: bool = False) -> str:
        item = str(value.get(name, "")).strip()
        if len(item) > limit:
            raise ValueError(f"{name} must be {limit} characters or fewer")
        if required and not item:
            raise ValueError(f"{name} is required")
        return item
    address = {
        "addressLine1": field("addressLine1", 160, True),
        "addressLine2": field("addressLine2", 160),
        "landmark": field("landmark", 120),
        "city": field("city", 80, True),
        "state": field("state", 80, True),
        "postalCode": field("postalCode", 12, True).upper().replace(" ", ""),
        "country": field("country", 60) or "India",
    }
    if not re.fullmatch(r"[A-Z0-9-]{4,12}", address["postalCode"]):
        raise ValueError("Enter a valid postal code / PIN code")
    return address


def address_key(address: dict) -> str:
    # MVP locality matching uses city + postal code. It is deliberately not described
    # as a precise 5 km radius; accurate distance matching requires a licensed geocoder.
    city = re.sub(r"\s+", " ", str(address.get("city", "")).strip().casefold())
    state = re.sub(r"\s+", " ", str(address.get("state", "")).strip().casefold())
    postal = re.sub(r"\s+", "", str(address.get("postalCode", "")).strip().casefold())
    return f"{postal}|{city}|{state}"


def public_response(item: dict) -> dict:
    return {
        key: item[key] for key in (
            "requestId", "responderId", "responderName", "status", "bloodGroup",
            "createdAt", "updatedAt", "respondedAt",
        ) if key in item
    }


def create_notification(user_id: str, notification_type: str, title: str, message: str,
                        request_id: str | None = None, visit_id: str | None = None) -> bool:
    record = {
        "notificationId": str(uuid.uuid4()),
        "userId": user_id,
        # Keep donorId populated for compatibility with existing DonorCreatedIndex consumers.
        "donorId": user_id,
        "notificationType": notification_type,
        "title": title[:120],
        "message": message[:400],
        "requestId": request_id or "",
        "visitId": visit_id or "",
        "createdAt": iso(now()),
        "status": "UNREAD",
    }
    try:
        NOTIFICATIONS.put_item(Item=record)
        return True
    except Exception as error:
        # A secondary alert failure must never turn a committed donor decision or
        # appointment booking into a reported API failure. Log for CloudWatch review.
        print("Could not persist in-app notification:", repr(error))
        return False


def request_owner(item: dict) -> str | None:
    return item.get("requesterUserId") or item.get("bankUserId")


def private_request(item: dict | None) -> dict | None:
    if not item:
        return None
    result = public_request(item) or {}
    if item.get("address"):
        result["address"] = item["address"]
    result["requesterName"] = item.get("requesterName", "")
    result["notes"] = item.get("notes", "")
    return result


def _handle_profile(event: dict, body: dict | None, method: str) -> dict:
    user_id, _, claims = require(event)
    if method == "GET":
        item = DONORS.get_item(Key={"userId": user_id}).get("Item")
        return response(200, item or {}, event)
    body = body or {}
    full_name = str(body.get("fullName", "")).strip()
    if not full_name or len(full_name) > 100:
        return response(400, {"error": "Enter your full name (maximum 100 characters)"}, event)
    try:
        age = bounded_int(body.get("age"), 13, 120, "Age")
        address = clean_address(body.get("address"))
    except (TypeError, ValueError) as error:
        return response(400, {"error": str(error)}, event)
    blood_group = body.get("bloodGroup")
    gender = str(body.get("gender", "PREFER_NOT_TO_SAY")).upper()
    if blood_group not in BLOOD_GROUPS:
        return response(400, {"error": "Choose a valid blood group"}, event)
    if gender not in GENDERS:
        return response(400, {"error": "Choose a valid gender option"}, event)
    phone = str(body.get("phone", "")).strip()
    if not E164.fullmatch(phone):
        return response(400, {"error": "Enter a phone number in international format, e.g. +919876543210"}, event)
    can_donate = body.get("canDonate", True) is True
    can_request = body.get("canRequest", True) is True
    if not can_donate and not can_request:
        return response(400, {"error": "Choose at least one: donate blood or request blood"}, event)
    consent_sms = body.get("consentSms") is True
    previous = DONORS.get_item(Key={"userId": user_id}).get("Item", {})
    timestamp = iso(now())
    item = {
        "userId": user_id,
        "email": str(claims.get("email", "")).lower(),
        "fullName": full_name,
        "age": age,
        "gender": gender,
        "bloodGroup": blood_group,
        "phone": phone,
        "address": address,
        "locationKey": address_key(address),
        "canDonate": can_donate,
        "canRequest": can_request,
        "available": body.get("available", True) is True and can_donate,
        "consentSms": consent_sms,
        "consentUpdatedAt": timestamp,
        "consentTextVersion": "winterdrop-sms-consent-v2",
        "createdAt": previous.get("createdAt", timestamp),
        "updatedAt": timestamp,
    }
    # Preserve old coordinate fields only for legacy accounts; new UI no longer collects them.
    if valid_coords(body.get("latitude"), body.get("longitude")):
        item["latitude"] = decimal_value(body["latitude"])
        item["longitude"] = decimal_value(body["longitude"])
    DONORS.put_item(Item=item)
    return response(200, {"message": "Profile saved successfully", "profile": item}, event)


def _handle_request_response(event: dict, request_id: str, body: dict) -> dict:
    donor_id, _, _ = require(event)
    profile = DONORS.get_item(Key={"userId": donor_id}).get("Item")
    if not profile or not profile.get("canDonate") or not profile.get("available", True):
        return response(403, {"error": "Complete your profile and enable donor availability before responding"}, event)
    request_item = REQUESTS.get_item(Key={"requestId": request_id}, ConsistentRead=True).get("Item")
    if not request_item:
        return response(404, {"error": "Blood request not found"}, event)
    if request_owner(request_item) == donor_id:
        return response(400, {"error": "You cannot respond to your own request"}, event)
    if request_item.get("status") not in ("OPEN", "IN_PROGRESS") or request_item.get("expiresAt", "") <= iso(now()):
        return response(409, {"error": "This request is no longer accepting responses"}, event)
    if profile.get("bloodGroup") != request_item.get("bloodGroup"):
        return response(403, {"error": "Your blood group does not match this request"}, event)
    if profile.get("locationKey") and request_item.get("locationKey"):
        if profile["locationKey"] != request_item["locationKey"]:
            return response(403, {"error": "This request is outside your current locality match"}, event)
    elif valid_coords(profile.get("latitude"), profile.get("longitude")) and valid_coords(request_item.get("latitude"), request_item.get("longitude")):
        if distance_km(profile["latitude"], profile["longitude"], request_item["latitude"], request_item["longitude"]) > float(request_item.get("radiusKm", 5)):
            return response(403, {"error": "This request is outside your matching radius"}, event)
    else:
        return response(403, {"error": "Your profile and request need a matching address locality"}, event)
    decision = str(body.get("decision", "")).upper()
    if decision not in ("ACCEPT", "DECLINE"):
        return response(400, {"error": "decision must be ACCEPT or DECLINE"}, event)
    timestamp = iso(now())
    status = "DONOR_ACCEPTED" if decision == "ACCEPT" else "DECLINED_BY_DONOR"
    item = {
        "requestId": request_id,
        "responderId": donor_id,
        "requesterUserId": request_owner(request_item),
        "responderName": profile.get("fullName", "Registered donor"),
        "bloodGroup": profile.get("bloodGroup"),
        "status": status,
        "createdAt": timestamp,
        "responderCreatedAt": timestamp,
        "respondedAt": timestamp,
        "updatedAt": timestamp,
    }
    # Commit the response only while the request and donor profile still satisfy
    # the same conditions used during matching. This closes the race where a
    # request expires/fills or a donor switches availability between the initial
    # reads and the response write.
    request_conditions = {
        "TableName": REQUESTS.name,
        "Key": {"requestId": {"S": request_id}},
        "ConditionExpression": "#status IN (:open, :progress) AND expiresAt > :now AND (attribute_not_exists(acceptedCount) OR acceptedCount < unitsRequired)",
        "ExpressionAttributeNames": {"#status": "status"},
        "ExpressionAttributeValues": {
            ":open": {"S": "OPEN"}, ":progress": {"S": "IN_PROGRESS"}, ":now": {"S": timestamp},
        },
    }
    donor_values = {
        ":group": {"S": str(profile.get("bloodGroup"))},
        ":can": {"BOOL": True},
        ":available": {"BOOL": True},
    }
    donor_condition = "bloodGroup=:group AND canDonate=:can AND available=:available"
    if profile.get("locationKey") and request_item.get("locationKey"):
        donor_condition += " AND locationKey=:location"
        donor_values[":location"] = {"S": str(profile["locationKey"])}
    else:
        donor_condition += " AND latitude=:lat AND longitude=:lon"
        donor_values[":lat"] = {"N": str(decimal_value(profile["latitude"]))}
        donor_values[":lon"] = {"N": str(decimal_value(profile["longitude"]))}
    donor_condition_check = {
        "TableName": DONORS.name,
        "Key": {"userId": {"S": donor_id}},
        "ConditionExpression": donor_condition,
        "ExpressionAttributeValues": donor_values,
    }
    transaction_items = [
        {"Put": {
            "TableName": RESPONSES.name,
            "Item": {key: {"S": str(value)} for key, value in item.items()},
            "ConditionExpression": "attribute_not_exists(requestId)",
        }},
        {"ConditionCheck": request_conditions},
        {"ConditionCheck": donor_condition_check},
    ]
    if decision == "ACCEPT" and request_owner(request_item):
        # Persist the requester's alert in the same transaction as the donor offer.
        # If DynamoDB commits the offer, the alert exists too; API retries cannot
        # create duplicate alerts because the ID is deterministic.
        owner_id = request_owner(request_item)
        alert_id = f"offer-accepted-{request_id}-{donor_id}"
        alert = {
            "notificationId": alert_id,
            "userId": owner_id,
            "donorId": owner_id,
            "notificationType": "REQUEST_ACCEPTED",
            "title": "A donor accepted your request",
            "message": f"{profile.get('fullName', 'A donor')} has accepted your {request_item.get('bloodGroup')} blood request. Review the offer and choose the next step.",
            "requestId": request_id,
            "visitId": "",
            "createdAt": timestamp,
            "status": "UNREAD",
        }
        transaction_items.append({"Put": {
            "TableName": NOTIFICATIONS.name,
            "Item": {key: {"S": str(value)} for key, value in alert.items()},
            "ConditionExpression": "attribute_not_exists(notificationId)",
        }})
    try:
        DYNAMODB.meta.client.transact_write_items(TransactItems=transaction_items)
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in ("TransactionCanceledException", "ConditionalCheckFailedException"):
            return response(409, {"error": "You have already responded, or the request/donor profile changed. Refresh and try again."}, event)
        raise
    return response(201, {"message": "Response recorded", "response": public_response(item)}, event)


def _handle_my_requests(event: dict) -> dict:
    user_id, _, _ = require(event)
    records = paginate_query(
        REQUESTS,
        IndexName="RequesterCreatedIndex",
        KeyConditionExpression=Key("requesterUserId").eq(user_id),
        ScanIndexForward=False,
    )
    own = []
    for item in records:
        own.append(private_request(item))
    return response(200, {"requests": own}, event)


def _handle_request_responses(event: dict, request_id: str) -> dict:
    user_id, _, _ = require(event)
    request_item = REQUESTS.get_item(Key={"requestId": request_id}).get("Item")
    if not request_item or request_owner(request_item) != user_id:
        return response(404, {"error": "Request not found"}, event)
    records = paginate_query(RESPONSES, KeyConditionExpression=Key("requestId").eq(request_id))
    return response(200, {"responses": [public_response(item) for item in records]}, event)


def _validate_visit(body: dict) -> tuple[str, str, str]:
    visit_type = str(body.get("visitType", "")).upper()
    visit_date = str(body.get("visitDate", "")).strip()
    visit_window = str(body.get("visitWindow", "")).strip()
    if visit_type not in VISIT_TYPES:
        raise ValueError("Choose a valid visit option")
    if visit_window not in VISIT_WINDOWS:
        raise ValueError("Choose one of the available visit time windows")
    try:
        parsed = datetime.fromisoformat(visit_date)
        if parsed.date() < now().date() or parsed.date() > (now() + timedelta(days=30)).date():
            raise ValueError
    except ValueError:
        raise ValueError("Choose a visit date from today through the next 30 days")
    return visit_type, visit_date, visit_window


def _handle_requester_decision(event: dict, request_id: str, donor_id: str, body: dict) -> dict:
    requester_id, _, _ = require(event)
    request_item = REQUESTS.get_item(Key={"requestId": request_id}, ConsistentRead=True).get("Item")
    if not request_item or request_owner(request_item) != requester_id:
        return response(404, {"error": "Request not found"}, event)
    donor_response = RESPONSES.get_item(Key={"requestId": request_id, "responderId": donor_id}).get("Item")
    if not donor_response or donor_response.get("status") != "DONOR_ACCEPTED":
        return response(409, {"error": "This donor offer is no longer awaiting your decision"}, event)
    decision = str(body.get("decision", "")).upper()
    timestamp = iso(now())
    if decision == "DECLINE":
        RESPONSES.update_item(
            Key={"requestId": request_id, "responderId": donor_id},
            UpdateExpression="SET #status=:status, updatedAt=:at",
            ConditionExpression="#status=:accepted",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":status": "DECLINED_BY_REQUESTER", ":accepted": "DONOR_ACCEPTED", ":at": timestamp},
        )
        create_notification(donor_id, "OFFER_DECLINED", "Your offer was declined", "The requester declined your offer. Thank you for responding.", request_id=request_id)
        return response(200, {"message": "Donor offer declined"}, event)
    if decision != "ACCEPT":
        return response(400, {"error": "decision must be ACCEPT or DECLINE"}, event)
    try:
        visit_type, visit_date, visit_window = _validate_visit(body)
        address = clean_address(request_item.get("address"))
    except ValueError as error:
        return response(400, {"error": str(error)}, event)
    accepted_count = int(request_item.get("acceptedCount", 0))
    required = int(request_item.get("unitsRequired", 1))
    if accepted_count >= required:
        return response(409, {"error": "The request has already been matched to the required number of donors"}, event)
    visit_id = str(uuid.uuid4())
    is_last = accepted_count + 1 >= required
    requester_profile = DONORS.get_item(Key={"userId": requester_id}).get("Item") or {}
    visit = {
        "visitId": visit_id,
        "requestId": request_id,
        "requesterUserId": requester_id,
        "requesterName": request_item.get("requesterName") or requester_profile.get("fullName", "Registered requester"),
        # Contact details are not exposed in the technician queue. They are returned
        # only from /lab-visits/assigned after a technician accepts the appointment.
        "requesterPhone": requester_profile.get("phone", ""),
        "donorId": donor_id,
        "visitType": visit_type,
        "visitDate": visit_date,
        "visitWindow": visit_window,
        "address": address,
        "status": "REQUESTED",
        "createdAt": timestamp,
        "updatedAt": timestamp,
    }
    try:
        DYNAMODB.meta.client.transact_write_items(TransactItems=[
            {"Update": {
                "TableName": RESPONSES.name,
                "Key": {"requestId": {"S": request_id}, "responderId": {"S": donor_id}},
                "UpdateExpression": "SET #status=:status, updatedAt=:at, visitId=:visit",
                "ConditionExpression": "#status=:donorAccepted",
                "ExpressionAttributeNames": {"#status": "status"},
                "ExpressionAttributeValues": {":status": {"S": "REQUESTER_ACCEPTED"}, ":at": {"S": timestamp}, ":visit": {"S": visit_id}, ":donorAccepted": {"S": "DONOR_ACCEPTED"}},
            }},
            {"Update": {
                "TableName": REQUESTS.name,
                "Key": {"requestId": {"S": request_id}},
                "UpdateExpression": "SET acceptedCount=if_not_exists(acceptedCount,:zero)+:one" + (", #status=:matched" if is_last else ""),
                "ConditionExpression": "acceptedCount=:previous AND unitsRequired > acceptedCount AND #status IN (:open,:progress) AND expiresAt > :now",
                "ExpressionAttributeNames": {"#status": "status"},
                "ExpressionAttributeValues": {":zero": {"N": "0"}, ":one": {"N": "1"}, ":previous": {"N": str(accepted_count)}, ":open": {"S": "OPEN"}, ":progress": {"S": "IN_PROGRESS"}, ":now": {"S": timestamp}, **({":matched": {"S": "MATCHED"}} if is_last else {})},
            }},
            {"Put": {"TableName": LAB_VISITS.name, "Item": {
                "visitId": {"S": visit_id}, "requestId": {"S": request_id}, "requesterUserId": {"S": requester_id},
                "requesterName": {"S": str(visit.get("requesterName", "Registered requester"))},
                "requesterPhone": {"S": str(visit.get("requesterPhone", ""))},
                "donorId": {"S": donor_id}, "visitType": {"S": visit_type},
                "visitDate": {"S": visit_date}, "visitWindow": {"S": visit_window}, "addressJson": {"S": json.dumps(address)},
                "status": {"S": "REQUESTED"}, "createdAt": {"S": timestamp}, "updatedAt": {"S": timestamp},
            }, "ConditionExpression": "attribute_not_exists(visitId)"}},
        ])
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in ("TransactionCanceledException", "ConditionalCheckFailedException"):
            return response(409, {"error": "The request changed while confirming this offer. Refresh and try again."}, event)
        raise
    create_notification(donor_id, "OFFER_ACCEPTED", "Your offer was accepted", "The requester accepted your offer and selected a follow-up appointment option.", request_id=request_id, visit_id=visit_id)
    create_notification(requester_id, "VISIT_REQUESTED", "Follow-up appointment requested", "Your selected visit option is awaiting a verified technician's confirmation.", request_id=request_id, visit_id=visit_id)
    return response(200, {"message": "Offer accepted and visit requested", "visit": {key: value for key, value in visit.items() if key != "address"}}, event)


def _handle_lab_visits(event: dict, path: str, method: str, body: dict) -> dict:
    user_id, groups, _ = require(event)
    if path == "/lab-visits/me" and method == "GET":
        records = paginate_query(LAB_VISITS, IndexName="RequesterCreatedIndex", KeyConditionExpression=Key("requesterUserId").eq(user_id), ScanIndexForward=False)
        output = []
        for item in records:
            value = dict(item)
            if value.get("addressJson"):
                value["address"] = json.loads(value.pop("addressJson"))
            output.append(value)
        return response(200, {"visits": output}, event)
    if path == "/lab-visits/queue" and method == "GET":
        require(event, "LAB_TECHS")
        records = paginate_query(LAB_VISITS, IndexName="StatusCreatedIndex", KeyConditionExpression=Key("status").eq("REQUESTED"), ScanIndexForward=False)
        # Keep home addresses hidden until the technician accepts the assignment.
        output = [{key: item[key] for key in ("visitId", "requestId", "visitType", "visitDate", "visitWindow", "status", "createdAt") if key in item} for item in records]
        return response(200, {"visits": output}, event)
    if path == "/lab-visits/assigned" and method == "GET":
        require(event, "LAB_TECHS")
        records = paginate_query(LAB_VISITS, IndexName="TechnicianCreatedIndex", KeyConditionExpression=Key("technicianId").eq(user_id), ScanIndexForward=False)
        output = []
        for item in records:
            # Only assigned technicians receive the minimum contact and address
            # details needed to coordinate the accepted appointment.
            value = {key: item[key] for key in ("visitId", "requestId", "requesterName", "requesterPhone", "visitType", "visitDate", "visitWindow", "status", "createdAt", "updatedAt") if key in item}
            if item.get("addressJson"):
                value["address"] = json.loads(item["addressJson"])
            output.append(value)
        return response(200, {"visits": output}, event)
    if path.startswith("/lab-visits/") and path.endswith("/reschedule") and method == "POST":
        visit_id = path.split("/")[-2]
        visit = LAB_VISITS.get_item(Key={"visitId": visit_id}, ConsistentRead=True).get("Item")
        if not visit or visit.get("requesterUserId") != user_id:
            return response(404, {"error": "Appointment not found"}, event)
        if visit.get("status") != "TECH_DECLINED":
            return response(409, {"error": "Only an appointment declined by a technician can be rescheduled"}, event)
        try:
            visit_type, visit_date, visit_window = _validate_visit(body)
        except ValueError as error:
            return response(400, {"error": str(error)}, event)
        try:
            LAB_VISITS.update_item(
                Key={"visitId": visit_id},
                UpdateExpression="SET #status=:requested, visitType=:type, visitDate=:date, visitWindow=:window, updatedAt=:at REMOVE technicianId",
                ConditionExpression="#status=:declined AND requesterUserId=:owner",
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={":requested": "REQUESTED", ":declined": "TECH_DECLINED", ":owner": user_id, ":type": visit_type, ":date": visit_date, ":window": visit_window, ":at": iso(now())},
            )
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return response(409, {"error": "This appointment changed while you were rescheduling. Refresh and try again."}, event)
            raise
        return response(200, {"message": "Appointment rescheduled and returned to the technician queue"}, event)
    if path.startswith("/lab-visits/") and path.endswith("/decision") and method == "POST":
        require(event, "LAB_TECHS")
        visit_id = path.split("/")[-2]
        decision = str(body.get("decision", "")).upper()
        if decision not in ("ACCEPT", "DECLINE"):
            return response(400, {"error": "decision must be ACCEPT or DECLINE"}, event)
        new_status = "TECH_ACCEPTED" if decision == "ACCEPT" else "TECH_DECLINED"
        try:
            if decision == "ACCEPT":
                result = LAB_VISITS.update_item(
                    Key={"visitId": visit_id},
                    UpdateExpression="SET #status=:status, technicianId=:tech, updatedAt=:at",
                    ConditionExpression="#status=:requested AND attribute_not_exists(technicianId)",
                    ExpressionAttributeNames={"#status": "status"},
                    ExpressionAttributeValues={":status": new_status, ":requested": "REQUESTED", ":tech": user_id, ":at": iso(now())},
                    ReturnValues="ALL_NEW",
                )
            else:
                # technicianId is the partition key of a GSI; never write an empty string
                # (DynamoDB index key attributes must be non-empty). Leave it absent.
                result = LAB_VISITS.update_item(
                    Key={"visitId": visit_id},
                    UpdateExpression="SET #status=:status, updatedAt=:at",
                    ConditionExpression="#status=:requested AND attribute_not_exists(technicianId)",
                    ExpressionAttributeNames={"#status": "status"},
                    ExpressionAttributeValues={":status": new_status, ":requested": "REQUESTED", ":at": iso(now())},
                    ReturnValues="ALL_NEW",
                )
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return response(409, {"error": "This visit has already been assigned or changed"}, event)
            raise
        visit = result.get("Attributes", {})
        create_notification(visit.get("requesterUserId", ""), "TECHNICIAN_UPDATE", "Technician appointment update", "A verified technician accepted your visit." if decision == "ACCEPT" else "A technician could not take this slot. Please choose another appointment option.", request_id=visit.get("requestId"), visit_id=visit_id)
        return response(200, {"message": f"Visit {new_status.lower()}", "status": new_status}, event)
    return response(404, {"error": "Lab visit route not found"}, event)


def _handle_donor_profile(event: dict, body: dict, method: str) -> dict:
    user_id, _, _ = require(event)
    if method == "GET":
        item = DONORS.get_item(Key={"userId": user_id}).get("Item")
        return response(200, item or {}, event)

    blood_group = body.get("bloodGroup")
    latitude, longitude = body.get("latitude"), body.get("longitude")
    if blood_group not in BLOOD_GROUPS or not valid_coords(latitude, longitude):
        return response(400, {"error": "Choose a valid blood group and provide valid latitude and longitude"}, event)
    phone = str(body.get("phone", "")).strip()
    if phone and not E164.fullmatch(phone):
        return response(400, {"error": "Phone must use international E.164 format, for example +919876543210"}, event)
    consent_sms = body.get("consentSms") is True
    if consent_sms and not phone:
        return response(400, {"error": "A valid phone number is required before enabling SMS alerts"}, event)
    previous = DONORS.get_item(Key={"userId": user_id}).get("Item", {})
    timestamp = iso(now())
    item = {
        "userId": user_id,
        "bloodGroup": blood_group,
        "latitude": decimal_value(latitude),
        "longitude": decimal_value(longitude),
        "available": body.get("available", True) is True,
        "consentSms": consent_sms,
        "phone": phone,
        "consentUpdatedAt": timestamp,
        "consentTextVersion": "winterdrop-sms-consent-v1",
        "createdAt": previous.get("createdAt", timestamp),
        "updatedAt": timestamp,
    }
    DONORS.put_item(Item=item)
    return response(200, {"message": "Donor profile saved", "donor": item}, event)


def _handle_request_feed(event: dict) -> dict:
    user_id, _, _ = require(event)
    donor = DONORS.get_item(Key={"userId": user_id}).get("Item")
    if not donor or not donor.get("canDonate", True) or not donor.get("available", True):
        return response(200, {"requests": []}, event)
    open_requests = paginate_query(
        REQUESTS,
        IndexName="StatusCreatedIndex",
        KeyConditionExpression=Key("status").eq("OPEN"),
        ScanIndexForward=False,
    )
    current_time = iso(now())
    visible = []
    for item in open_requests:
        if request_owner(item) == user_id:
            continue
        if item.get("expiresAt", "") <= current_time:
            continue
        if int(item.get("acceptedCount", item.get("unitsPledged", 0))) >= int(item.get("unitsRequired", 1)):
            continue
        if item.get("bloodGroup") != donor.get("bloodGroup"):
            continue
        if item.get("locationKey") and donor.get("locationKey"):
            if item.get("locationKey") != donor.get("locationKey"):
                continue
            safe_item = public_request(item)
            safe_item["locationMatch"] = "Same PIN code and city"
        elif valid_coords(donor.get("latitude"), donor.get("longitude")) and valid_coords(item.get("latitude"), item.get("longitude")):
            km = distance_km(donor["latitude"], donor["longitude"], item["latitude"], item["longitude"])
            if km > float(item.get("radiusKm", 5)):
                continue
            safe_item = public_request(item)
            safe_item["distanceKm"] = round(km, 2)
        else:
            continue
        previous = RESPONSES.get_item(Key={"requestId": item["requestId"], "responderId": user_id}).get("Item")
        if previous:
            # A donor's decline or acceptance removes this request from their action queue.
            continue
        visible.append(safe_item)
    return response(200, {"requests": visible}, event)


def _handle_bank_application_upload_url(event: dict, body: dict) -> dict:
    user_id, _, _ = require(event)
    file_name = str(body.get("fileName", "")).strip()
    extension = PurePosixPath(file_name.replace("\\", "/")).suffix.lower()
    content_type = APPLICATION_FILE_TYPES.get(extension)
    if not file_name or not content_type or body.get("contentType") != content_type:
        return response(400, {"error": "Upload a PDF, PNG or JPEG registration document"}, event)
    try:
        size_bytes = bounded_int(body.get("sizeBytes"), 1, MAX_DOCUMENT_BYTES, "File size")
    except (TypeError, ValueError) as error:
        return response(400, {"error": str(error)}, event)
    if not BANK_DOCUMENTS_BUCKET:
        return response(503, {"error": "Bank document storage is not configured"}, event)
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", PurePosixPath(file_name.replace("\\", "/")).name)[:100]
    key = f"bank-verification/{user_id}/{uuid.uuid4().hex}/{safe_name}"
    post = S3.generate_presigned_post(
        Bucket=BANK_DOCUMENTS_BUCKET,
        Key=key,
        Fields={"Content-Type": content_type},
        Conditions=[{"Content-Type": content_type}, ["content-length-range", 1, MAX_DOCUMENT_BYTES]],
        ExpiresIn=300,
    )
    return response(200, {"upload": post, "fileKey": key, "maxBytes": MAX_DOCUMENT_BYTES}, event)


def _handle_bank_application_create(event: dict, body: dict) -> dict:
    user_id, _, claims = require(event)
    bank_name = str(body.get("bankName", "")).strip()
    registration_number = str(body.get("registrationNumber", "")).strip()
    address = str(body.get("address", "")).strip()
    contact_phone = str(body.get("contactPhone", "")).strip()
    document_key = str(body.get("documentKey", "")).strip()
    if not bank_name or len(bank_name) > 120:
        return response(400, {"error": "Enter a blood bank name (maximum 120 characters)"}, event)
    if not registration_number or len(registration_number) > 80:
        return response(400, {"error": "Enter the institution registration number"}, event)
    if not address or len(address) > 400:
        return response(400, {"error": "Enter the institution address"}, event)
    if not E164.fullmatch(contact_phone):
        return response(400, {"error": "Contact phone must use international E.164 format"}, event)
    prefix = f"bank-verification/{user_id}/"
    if not BANK_DOCUMENTS_BUCKET or not document_key.startswith(prefix):
        return response(400, {"error": "Upload the verification document before submitting the application"}, event)
    try:
        uploaded = S3.head_object(Bucket=BANK_DOCUMENTS_BUCKET, Key=document_key)
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
            return response(400, {"error": "The uploaded verification document could not be found. Please upload it again."}, event)
        raise
    expected_type = APPLICATION_FILE_TYPES.get(PurePosixPath(document_key).suffix.lower())
    uploaded_size = int(uploaded.get("ContentLength", 0))
    uploaded_type = uploaded.get("ContentType", "")
    if not expected_type or uploaded_type != expected_type or not 1 <= uploaded_size <= MAX_DOCUMENT_BYTES:
        return response(400, {"error": "The uploaded file must be a PDF, PNG or JPEG no larger than 5 MB. Please upload it again."}, event)
    previous = paginate_query(
        BANK_APPLICATIONS,
        IndexName="ApplicantCreatedIndex",
        KeyConditionExpression=Key("applicantUserId").eq(user_id),
        ScanIndexForward=False,
    )
    if any(item.get("status") in ("PENDING", "APPROVED") for item in previous):
        return response(409, {"error": "You already have a pending or approved blood bank application"}, event)
    application_id = str(uuid.uuid4())
    created_at = iso(now())
    username = claims.get("cognito:username") or claims.get("username") or claims.get("email") or user_id
    item = {
        "applicationId": application_id,
        "applicantUserId": user_id,
        "cognitoUsername": username,
        "bankName": bank_name,
        "registrationNumber": registration_number,
        "address": address,
        "contactPhone": contact_phone,
        "documentKey": document_key,
        "status": "PENDING",
        "createdAt": created_at,
    }
    BANK_APPLICATIONS.put_item(Item=item, ConditionExpression="attribute_not_exists(applicationId)")
    return response(201, {"message": "Application submitted for administrator review", "application": public_application(item)}, event)


def _handle_my_bank_applications(event: dict) -> dict:
    user_id, _, _ = require(event)
    records = paginate_query(
        BANK_APPLICATIONS,
        IndexName="ApplicantCreatedIndex",
        KeyConditionExpression=Key("applicantUserId").eq(user_id),
        ScanIndexForward=False,
    )
    return response(200, {"applications": [public_application(item) for item in records]}, event)


def _handle_admin_bank_applications(event: dict, path: str, method: str) -> dict:
    admin_id, _, _ = require(event, "ADMINS")
    parts = [part for part in path.split("/") if part]
    if len(parts) == 2 and method == "GET":
        records = paginate_query(
            BANK_APPLICATIONS,
            IndexName="StatusCreatedIndex",
            KeyConditionExpression=Key("status").eq("PENDING"),
            ScanIndexForward=False,
        )
        return response(200, {"applications": [public_application(item) for item in records]}, event)

    if len(parts) == 4 and parts[3] == "document-url" and method == "GET":
        application = BANK_APPLICATIONS.get_item(Key={"applicationId": parts[2]}).get("Item")
        if not application:
            return response(404, {"error": "Application not found"}, event)
        url = S3.generate_presigned_url(
            "get_object",
            Params={"Bucket": BANK_DOCUMENTS_BUCKET, "Key": application["documentKey"]},
            ExpiresIn=300,
        )
        return response(200, {"url": url}, event)

    if len(parts) == 4 and parts[3] in ("approve", "reject") and method == "POST":
        application_id = parts[2]
        application = BANK_APPLICATIONS.get_item(Key={"applicationId": application_id}, ConsistentRead=True).get("Item")
        if not application:
            return response(404, {"error": "Application not found"}, event)
        if application.get("status") != "PENDING":
            return response(409, {"error": "Only pending applications can be reviewed"}, event)
        timestamp = iso(now())
        new_status = "APPROVED" if parts[3] == "approve" else "REJECTED"
        BANK_APPLICATIONS.update_item(
            Key={"applicationId": application_id},
            UpdateExpression="SET #status=:status, reviewedAt=:at, reviewedBy=:admin",
            ConditionExpression="#status=:pending",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":status": new_status, ":at": timestamp, ":admin": admin_id, ":pending": "PENDING"},
        )
        if new_status == "APPROVED":
            if not USER_POOL_ID:
                raise RuntimeError("USER_POOL_ID is not configured; cannot grant the BLOOD_BANKS role")
            try:
                COGNITO.admin_add_user_to_group(
                    UserPoolId=USER_POOL_ID,
                    Username=application["cognitoUsername"],
                    GroupName="BLOOD_BANKS",
                )
            except Exception:
                # Roll back approval if Cognito role assignment fails. Keep the application reviewable.
                try:
                    BANK_APPLICATIONS.update_item(
                        Key={"applicationId": application_id},
                        UpdateExpression="SET #status=:pending REMOVE reviewedAt, reviewedBy",
                        ConditionExpression="#status=:approved",
                        ExpressionAttributeNames={"#status": "status"},
                        ExpressionAttributeValues={":pending": "PENDING", ":approved": "APPROVED"},
                    )
                except Exception as rollback_error:
                    print("CRITICAL: bank application approval rollback failed:", repr(rollback_error))
                raise
        return response(200, {"message": f"Application {new_status.lower()}", "status": new_status}, event)

    return response(404, {"error": "Admin bank application route not found"}, event)


def _handle_claim(event: dict, request_id: str, body: dict) -> dict:
    user_id, _, _ = require(event)
    request_item = REQUESTS.get_item(Key={"requestId": request_id}).get("Item")
    if not request_item:
        return response(404, {"error": "Request not found"}, event)
    donor = DONORS.get_item(Key={"userId": user_id}).get("Item")
    if not donor:
        return response(400, {"error": "Complete your donor profile before pledging"}, event)
    if donor.get("bloodGroup") != request_item.get("bloodGroup"):
        return response(403, {"error": "This request is not an exact blood-group match"}, event)
    if not donor.get("available", False):
        return response(403, {"error": "Your donor availability is turned off"}, event)
    if not valid_coords(donor.get("latitude"), donor.get("longitude")):
        return response(400, {"error": "Your donor profile has invalid location coordinates"}, event)

    km = distance_km(donor["latitude"], donor["longitude"], request_item["latitude"], request_item["longitude"])
    if km > float(request_item.get("radiusKm", 5)):
        return response(403, {"error": "You are outside the request radius"}, event)

    expires_at = datetime.fromisoformat(request_item["expiresAt"].replace("Z", "+00:00"))
    current = now()
    default_slot = min(current + timedelta(minutes=30), expires_at - timedelta(minutes=1))
    slot_raw = str(body.get("slotTime") or iso(default_slot))
    try:
        slot_dt = datetime.fromisoformat(slot_raw.replace("Z", "+00:00"))
        if slot_dt.tzinfo is None or slot_dt <= current or slot_dt >= expires_at:
            raise ValueError
        slot = iso(slot_dt)
    except (TypeError, ValueError):
        return response(400, {"error": "slotTime must be a future ISO-8601 timestamp before request expiry"}, event)

    try:
        DYNAMODB.meta.client.transact_write_items(
            TransactItems=[
                {
                    "Put": {
                        "TableName": RESERVATIONS.name,
                        "Item": {
                            "requestId": {"S": request_id},
                            "donorId": {"S": user_id},
                            "status": {"S": "PLEDGED"},
                            "slotTime": {"S": slot},
                            "createdAt": {"S": iso(current)},
                            "distanceKm": {"N": str(round(km, 2))},
                        },
                        "ConditionExpression": "attribute_not_exists(requestId) OR #status=:cancelled",
                        "ExpressionAttributeNames": {"#status": "status"},
                        "ExpressionAttributeValues": {":cancelled": {"S": "CANCELLED"}},
                    }
                },
                {
                    "Update": {
                        "TableName": REQUESTS.name,
                        "Key": {"requestId": {"S": request_id}},
                        "UpdateExpression": "SET unitsPledged = if_not_exists(unitsPledged,:zero) + :one",
                        "ConditionExpression": "#status = :open AND expiresAt > :now AND unitsPledged < unitsRequired",
                        "ExpressionAttributeNames": {"#status": "status"},
                        "ExpressionAttributeValues": {
                            ":zero": {"N": "0"}, ":one": {"N": "1"},
                            ":open": {"S": "OPEN"}, ":now": {"S": iso(current)},
                        },
                    }
                },
                {
                    "ConditionCheck": {
                        "TableName": DONORS.name,
                        "Key": {"userId": {"S": user_id}},
                        # Re-check every donor attribute used for matching inside the
                        # transaction. This prevents a donor from moving/turning off
                        # availability between the initial read and reservation commit.
                        "ConditionExpression": "bloodGroup=:group AND available=:available AND latitude=:lat AND longitude=:lon",
                        "ExpressionAttributeValues": {
                            ":group": {"S": request_item["bloodGroup"]},
                            ":available": {"BOOL": True},
                            ":lat": {"N": str(decimal_value(donor["latitude"]))},
                            ":lon": {"N": str(decimal_value(donor["longitude"]))},
                        },
                    }
                },
            ]
        )
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in ("TransactionCanceledException", "ConditionalCheckFailedException"):
            return response(409, {"error": "Already pledged, request filled, expired, or no longer open"}, event)
        raise

    latest = REQUESTS.get_item(Key={"requestId": request_id}, ConsistentRead=True).get("Item", {})
    if int(latest.get("unitsPledged", 0)) >= int(latest.get("unitsRequired", 1)):
        try:
            REQUESTS.update_item(
                Key={"requestId": request_id},
                UpdateExpression="SET #status=:filled",
                ConditionExpression="unitsPledged >= unitsRequired AND #status=:open",
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={":filled": "FILLED", ":open": "OPEN"},
            )
        except ClientError:
            # A concurrent cancel/expiry may have transitioned it already; the transaction is still safe.
            pass
    return response(
        201,
        {
            "message": "Donation slot pledged. This is a reservation, not confirmation of donation.",
            "reservation": {"requestId": request_id, "donorId": user_id, "slotTime": slot},
            "unitsPledged": int(latest.get("unitsPledged", 0)),
        },
        event,
    )


def _handle_cancel(event: dict, request_id: str) -> dict:
    user_id, _, _ = require(event)
    current = iso(now())
    request_item = REQUESTS.get_item(Key={"requestId": request_id}, ConsistentRead=True).get("Item")
    if not request_item:
        return response(404, {"error": "Request not found"}, event)
    expired = request_item.get("status") == "EXPIRED" or request_item.get("expiresAt", "") <= current
    try:
        if expired:
            DYNAMODB.meta.client.transact_write_items(
                TransactItems=[
                    {
                        "Update": {
                            "TableName": RESERVATIONS.name,
                            "Key": {"requestId": {"S": request_id}, "donorId": {"S": user_id}},
                            "UpdateExpression": "SET #status=:cancelled, cancelledAt=:at",
                            "ConditionExpression": "#status=:pledged",
                            "ExpressionAttributeNames": {"#status": "status"},
                            "ExpressionAttributeValues": {":cancelled": {"S": "CANCELLED"}, ":pledged": {"S": "PLEDGED"}, ":at": {"S": current}},
                        }
                    },
                    {
                        "Update": {
                            "TableName": REQUESTS.name,
                            "Key": {"requestId": {"S": request_id}},
                            "UpdateExpression": "SET unitsPledged=unitsPledged-:one",
                            "ConditionExpression": "unitsPledged >= :one AND (#status=:expired OR expiresAt <= :now)",
                            "ExpressionAttributeNames": {"#status": "status"},
                            "ExpressionAttributeValues": {":one": {"N": "1"}, ":expired": {"S": "EXPIRED"}, ":now": {"S": current}},
                        }
                    },
                ]
            )
        else:
            DYNAMODB.meta.client.transact_write_items(
                TransactItems=[
                    {
                        "Update": {
                            "TableName": RESERVATIONS.name,
                            "Key": {"requestId": {"S": request_id}, "donorId": {"S": user_id}},
                            "UpdateExpression": "SET #status=:cancelled, cancelledAt=:at",
                            "ConditionExpression": "#status=:pledged",
                            "ExpressionAttributeNames": {"#status": "status"},
                            "ExpressionAttributeValues": {":cancelled": {"S": "CANCELLED"}, ":pledged": {"S": "PLEDGED"}, ":at": {"S": current}},
                        }
                    },
                    {
                        "Update": {
                            "TableName": REQUESTS.name,
                            "Key": {"requestId": {"S": request_id}},
                            "UpdateExpression": "SET unitsPledged=unitsPledged-:one, #status=:open",
                            "ConditionExpression": "unitsPledged >= :one AND expiresAt > :now AND (#status=:open OR #status=:filled)",
                            "ExpressionAttributeNames": {"#status": "status"},
                            "ExpressionAttributeValues": {":one": {"N": "1"}, ":open": {"S": "OPEN"}, ":filled": {"S": "FILLED"}, ":now": {"S": current}},
                        }
                    },
                ]
            )
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in ("TransactionCanceledException", "ConditionalCheckFailedException"):
            return response(409, {"error": "No cancellable pledge found, or the request changed while cancelling"}, event)
        raise
    return response(200, {"message": "Pledge cancelled"}, event)


def _handle_confirm(event: dict, request_id: str, body: dict) -> dict:
    bank_user_id, _, _ = require(event, "BLOOD_BANKS")
    donor_id = str(body.get("donorId", "")).strip()
    if not donor_id:
        return response(400, {"error": "donorId is required"}, event)
    timestamp = iso(now())
    try:
        DYNAMODB.meta.client.transact_write_items(
            TransactItems=[
                {
                    "Update": {
                        "TableName": RESERVATIONS.name,
                        "Key": {"requestId": {"S": request_id}, "donorId": {"S": donor_id}},
                        "UpdateExpression": "SET #status=:confirmed, confirmedAt=:at",
                        "ConditionExpression": "#status=:pledged",
                        "ExpressionAttributeNames": {"#status": "status"},
                        "ExpressionAttributeValues": {":confirmed": {"S": "CONFIRMED"}, ":pledged": {"S": "PLEDGED"}, ":at": {"S": timestamp}},
                    }
                },
                {
                    "Update": {
                        "TableName": REQUESTS.name,
                        "Key": {"requestId": {"S": request_id}},
                        "UpdateExpression": "SET unitsConfirmed=if_not_exists(unitsConfirmed,:zero)+:one",
                        "ConditionExpression": "bankUserId=:uid AND unitsConfirmed < unitsPledged",
                        "ExpressionAttributeValues": {":zero": {"N": "0"}, ":one": {"N": "1"}, ":uid": {"S": bank_user_id}},
                    }
                },
            ]
        )
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in ("TransactionCanceledException", "ConditionalCheckFailedException"):
            return response(409, {"error": "Reservation is not confirmable or this request belongs to another bank"}, event)
        raise
    return response(200, {"message": "Donation confirmation recorded by blood bank staff"}, event)


def handler(event: dict, context: Any) -> dict:
    if get_method(event) == "OPTIONS":
        return response(200, {"ok": True}, event)
    try:
        method, path = get_method(event), get_path(event)
        body = body_of(event) if event.get("body") else {}

        if path in ("/", "/health") and method == "GET":
            return response(200, {"ok": True, "service": "WinterDrop", "message": "WinterDrop API is running"}, event)

        if path == "/profile/me":
            return _handle_profile(event, body, "GET")
        if path == "/profile" and method == "POST":
            return _handle_profile(event, body, "POST")
        if path == "/donors/me":
            return _handle_donor_profile(event, body, method)
        if path == "/donors" and method == "POST":
            return _handle_donor_profile(event, body, "POST")
        if path == "/requests" and method == "GET":
            return _handle_request_feed(event)
        if path == "/requests" and method == "POST":
            user_id, groups, claims = require(event)
            group = body.get("bloodGroup")
            if group not in BLOOD_GROUPS:
                return response(400, {"error": "Select a valid blood group"}, event)
            try:
                units = bounded_int(body.get("unitsRequired", 1), 1, 10, "Units required")
                hours = bounded_int(body.get("hoursOpen", 24), 1, 24, "Request lifetime")
            except (TypeError, ValueError) as error:
                return response(400, {"error": str(error)}, event)
            created = now()
            expiry = created + timedelta(hours=hours)
            request_id = str(uuid.uuid4())
            # New personal requests use structured postal addresses. Legacy verified-bank
            # requests with coordinates remain supported for existing accounts.
            if isinstance(body.get("address"), dict):
                profile = DONORS.get_item(Key={"userId": user_id}).get("Item")
                if not profile or not profile.get("canRequest", True):
                    return response(403, {"error": "Complete your user profile before creating a blood request"}, event)
                address = clean_address(body.get("address"))
                requester_name = profile.get("fullName") or str(claims.get("name") or "Registered user")
                urgency = str(body.get("urgency", "STANDARD")).upper()
                if urgency not in ("STANDARD", "URGENT", "CRITICAL"):
                    return response(400, {"error": "Choose a valid urgency level"}, event)
                recipient_age_raw = body.get("recipientAge")
                recipient_age = None if recipient_age_raw in (None, "") else bounded_int(recipient_age_raw, 0, 120, "Recipient age")
                notes = str(body.get("notes", "")).strip()
                if len(notes) > 300:
                    return response(400, {"error": "Additional notes must be 300 characters or fewer"}, event)
                item = {
                    "requestId": request_id,
                    "requesterUserId": user_id,
                    "requesterName": requester_name,
                    "requestType": "PERSONAL",
                    "bloodGroup": group,
                    "unitsRequired": units,
                    "unitsPledged": 0,
                    "unitsConfirmed": 0,
                    "acceptedCount": 0,
                    "hospital": "Private blood request",
                    "bankName": "Community request",
                    "address": address,
                    "locationKey": address_key(address),
                    "city": address["city"],
                    "state": address["state"],
                    "postalCode": address["postalCode"],
                    "urgency": urgency,
                    "recipientAge": recipient_age if recipient_age is not None else -1,
                    "notes": notes,
                    "status": "OPEN",
                    "createdAt": iso(created),
                    "expiresAt": iso(expiry),
                    "expiresEpoch": int(expiry.timestamp()),
                }
            else:
                # Compatibility path for an existing verified blood-bank account.
                if "BLOOD_BANKS" not in groups:
                    return response(400, {"error": "Use the address form to create a personal request"}, event)
                hospital = str(body.get("hospital", "")).strip()
                bank_name = str(body.get("bankName", "")).strip()
                if not hospital and not bank_name:
                    return response(400, {"error": "Enter the registered blood bank or hospital name"}, event)
                if not valid_coords(body.get("latitude"), body.get("longitude")):
                    return response(400, {"error": "Provide valid bank coordinates"}, event)
                try:
                    radius = float(body.get("radiusKm", 5))
                    if not math.isfinite(radius) or not 1 <= radius <= 25:
                        raise ValueError("Matching radius must be between 1 and 25 km")
                except (TypeError, ValueError) as error:
                    return response(400, {"error": str(error)}, event)
                item = {
                    "requestId": request_id,
                    "bankUserId": user_id,
                    "requestType": "BANK",
                    "bankName": (bank_name or hospital)[:100],
                    "hospital": hospital[:120],
                    "bloodGroup": group,
                    "unitsRequired": units,
                    "unitsPledged": 0,
                    "unitsConfirmed": 0,
                    "acceptedCount": 0,
                    "latitude": decimal_value(body["latitude"]),
                    "longitude": decimal_value(body["longitude"]),
                    "radiusKm": decimal_value(radius),
                    "status": "OPEN",
                    "createdAt": iso(created),
                    "expiresAt": iso(expiry),
                    "expiresEpoch": int(expiry.timestamp()),
                }
            REQUESTS.put_item(Item=item, ConditionExpression="attribute_not_exists(requestId)")
            queued = request_notification(item)
            return response(201, {"request": public_request(item), "notificationsQueued": queued, "message": "Blood request published"}, event)

        if path == "/requests/mine" and method == "GET":
            return _handle_my_requests(event)
        if path == "/lab-visits/me" or path in ("/lab-visits/queue", "/lab-visits/assigned") or (path.startswith("/lab-visits/") and (path.endswith("/decision") or path.endswith("/reschedule"))):
            return _handle_lab_visits(event, path, method, body)
        if path.startswith("/requests/") and path.endswith("/respond") and method == "POST":
            return _handle_request_response(event, path.split("/")[-2], body)
        if path.startswith("/requests/") and "/responses/" in path and path.endswith("/decision") and method == "POST":
            parts = [part for part in path.split("/") if part]
            if len(parts) == 5:
                return _handle_requester_decision(event, parts[1], parts[3], body)
        if path.startswith("/requests/") and path.endswith("/responses") and method == "GET":
            return _handle_request_responses(event, path.split("/")[-2])

        if path == "/notifications/me" and method == "GET":
            user_id, _, _ = require(event)
            records = paginate_query(
                NOTIFICATIONS,
                IndexName="UserCreatedIndex",
                KeyConditionExpression=Key("userId").eq(user_id),
                ScanIndexForward=False,
            )
            return response(200, {"notifications": records}, event)

        if path.startswith("/notifications/") and path.endswith("/read") and method == "POST":
            user_id, _, _ = require(event)
            notification_id = path.split("/")[-2]
            record = NOTIFICATIONS.get_item(Key={"notificationId": notification_id}).get("Item")
            if not record or record.get("donorId") != user_id:
                return response(404, {"error": "Notification not found"}, event)
            NOTIFICATIONS.update_item(
                Key={"notificationId": notification_id},
                UpdateExpression="SET #status=:read, readAt=:at",
                ConditionExpression="donorId=:uid",
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={":read": "READ", ":at": iso(now()), ":uid": user_id},
            )
            return response(200, {"message": "Notification marked as read"}, event)

        if path == "/reservations/me" and method == "GET":
            user_id, _, _ = require(event)
            records = paginate_query(
                RESERVATIONS,
                IndexName="DonorReservationsIndex",
                KeyConditionExpression=Key("donorId").eq(user_id),
                ScanIndexForward=False,
            )
            visible = []
            for reservation in records:
                request_item = REQUESTS.get_item(Key={"requestId": reservation["requestId"]}).get("Item")
                visible.append({
                    "requestId": reservation["requestId"],
                    "status": reservation.get("status"),
                    "slotTime": reservation.get("slotTime"),
                    "createdAt": reservation.get("createdAt"),
                    "confirmedAt": reservation.get("confirmedAt"),
                    "cancelledAt": reservation.get("cancelledAt"),
                    "distanceKm": reservation.get("distanceKm"),
                    "request": public_request(request_item),
                })
            return response(200, {"reservations": visible}, event)

        if path == "/banks/applications/upload-url" and method == "POST":
            return _handle_bank_application_upload_url(event, body)
        if path == "/banks/applications" and method == "POST":
            return _handle_bank_application_create(event, body)
        if path == "/banks/applications/me" and method == "GET":
            return _handle_my_bank_applications(event)
        if path.startswith("/admin/bank-applications"):
            return _handle_admin_bank_applications(event, path, method)

        if path == "/banks/requests" and method == "GET":
            user_id, _, _ = require(event, "BLOOD_BANKS")
            records = paginate_query(
                REQUESTS,
                IndexName="BankCreatedIndex",
                KeyConditionExpression=Key("bankUserId").eq(user_id),
                ScanIndexForward=False,
            )
            return response(200, {"requests": [public_request(item) for item in records]}, event)

        if path.startswith("/requests/") and path.endswith("/claim") and method == "POST":
            return _handle_claim(event, path.split("/")[-2], body)
        if path.startswith("/requests/") and path.endswith("/cancel") and method == "POST":
            return _handle_cancel(event, path.split("/")[-2])
        if path.startswith("/requests/") and path.endswith("/confirm") and method == "POST":
            return _handle_confirm(event, path.split("/")[-2], body)
        if path.startswith("/requests/") and method == "GET":
            user_id, groups, _ = require(event)
            request_id = path.split("/")[-1]
            request_item = REQUESTS.get_item(Key={"requestId": request_id}).get("Item")
            if not request_item:
                return response(404, {"error": "Request not found"}, event)
            if "BLOOD_BANKS" in groups and request_item.get("bankUserId") == user_id:
                records = paginate_query(RESERVATIONS, KeyConditionExpression=Key("requestId").eq(request_id))
                safe_reservations = [
                    {key: item[key] for key in ("requestId", "donorId", "status", "slotTime", "createdAt", "confirmedAt", "cancelledAt", "distanceKm") if key in item}
                    for item in records
                ]
                return response(200, {"request": request_item, "reservations": safe_reservations}, event)
            own = RESERVATIONS.get_item(Key={"requestId": request_id, "donorId": user_id}).get("Item")
            return response(200, {"request": public_request(request_item), "myReservation": own}, event)

        return response(404, {"error": "Route not found", "path": path, "method": method}, event)
    except PermissionError as error:
        code = 401 if str(error) == "Authentication required" else 403
        return response(code, {"error": str(error)}, event)
    except ValueError as error:
        return response(400, {"error": str(error)}, event)
    except ClientError as error:
        print("AWS operation failed:", error.response.get("Error", {}).get("Code"), error.response.get("Error", {}).get("Message"))
        return response(500, {"error": "AWS operation failed", "code": error.response.get("Error", {}).get("Code", "Unknown")}, event)
    except Exception as error:
        print("Unhandled API error:", repr(error))
        return response(500, {"error": "Internal server error"}, event)


def notification_handler(event: dict, context: Any) -> dict:
    processed = 0
    for record in event.get("Records", []):
        try:
            payload = json.loads(record.get("body") or "{}")
            request_id = payload.get("requestId")
            if not request_id:
                continue
            request_item = REQUESTS.get_item(Key={"requestId": request_id}).get("Item")
            if request_item:
                # Queue delivery may happen after closure/expiry. Never send stale alerts.
                if (
                    request_item.get("status") == "OPEN"
                    and request_item.get("expiresAt", "") > iso(now())
                    and int(request_item.get("unitsPledged", 0)) < int(request_item.get("unitsRequired", 1))
                ):
                    notify_matches(request_item)
            processed += 1
        except Exception as error:
            print("Notification record failed; SQS will retry:", repr(error))
            raise
    return {"processed": processed}


def expire_handler(event: dict, context: Any) -> dict:
    cutoff = iso(now())
    expired_count = 0
    filled_count = 0
    last_key = None
    while True:
        arguments = {
            "IndexName": "StatusCreatedIndex",
            "KeyConditionExpression": Key("status").eq("OPEN"),
        }
        if last_key:
            arguments["ExclusiveStartKey"] = last_key
        page = REQUESTS.query(**arguments)
        for item in page.get("Items", []):
            # Reconcile the status even if the request Lambda committed the final
            # pledge transaction but timed out before changing OPEN -> FILLED.
            is_filled = int(item.get("unitsPledged", 0)) >= int(item.get("unitsRequired", 1))
            is_expired = item.get("expiresAt", "") <= cutoff
            if not (is_filled or is_expired):
                continue
            target_status = "FILLED" if is_filled else "EXPIRED"
            try:
                if is_filled:
                    REQUESTS.update_item(
                        Key={"requestId": item["requestId"]},
                        UpdateExpression="SET #status=:target",
                        ConditionExpression="#status=:open AND unitsPledged >= unitsRequired",
                        ExpressionAttributeNames={"#status": "status"},
                        ExpressionAttributeValues={":target": target_status, ":open": "OPEN"},
                    )
                else:
                    REQUESTS.update_item(
                        Key={"requestId": item["requestId"]},
                        UpdateExpression="SET #status=:target",
                        ConditionExpression="#status=:open AND expiresAt <= :now AND unitsPledged < unitsRequired",
                        ExpressionAttributeNames={"#status": "status"},
                        ExpressionAttributeValues={":target": target_status, ":open": "OPEN", ":now": cutoff},
                    )
                if target_status == "FILLED":
                    filled_count += 1
                else:
                    expired_count += 1
            except ClientError:
                # A concurrent pledge/cancellation/state transition is expected;
                # don't fail the entire scheduled reconciliation sweep.
                continue
        last_key = page.get("LastEvaluatedKey")
        if not last_key:
            break
    print("Reconciled requests — expired:", expired_count, "filled:", filled_count)
    return {"expired": expired_count, "filled": filled_count}
>>>>>>> efcc4ac (debugged)
