<<<<<<< HEAD
import { useEffect, useState } from 'react';
import { signIn, signUp, confirmSignUp, signOut, getCurrentUser, fetchAuthSession } from 'aws-amplify/auth';
import { HeartPulse, MapPin, ShieldCheck, Clock3, LogOut, PlusCircle, Droplets, RefreshCw } from 'lucide-react';

const API = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '');
const groups=['O-','O+','A-','A+','B-','B+','AB-','AB+'];
type Req={requestId:string;bloodGroup:string;unitsRequired:number;unitsPledged:number;hospital:string;bankName:string;radiusKm:number;expiresAt:string;status:string};
export default function App(){
 const [user,setUser]=useState<any>(null),[mode,setMode]=useState('signin'),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[code,setCode]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false),[requests,setRequests]=useState<Req[]>([]),[bankRequests,setBankRequests]=useState<any[]>([]),[bankDetails,setBankDetails]=useState<Record<string,any[]>>({}),[profile,setProfile]=useState<any>(null),[tab,setTab]=useState('feed');
 const [bloodGroup,setBloodGroup]=useState('O-'),[phone,setPhone]=useState(''),[consent,setConsent]=useState(false),[lat,setLat]=useState(''),[lon,setLon]=useState(''),[hospital,setHospital]=useState(''),[units,setUnits]=useState('2'),[radius,setRadius]=useState('5');
 async function refresh(){try{const s=await fetchAuthSession();const t=s.tokens?.idToken?.toString()||'';const [r,p,br]=await Promise.all([fetch(API+'/requests',{headers:{Authorization:t}}),fetch(API+'/donors/me',{headers:{Authorization:t}}),fetch(API+'/banks/requests',{headers:{Authorization:t}})]);if(r.ok)setRequests((await r.json()).requests||[]);if(p.ok){const saved=await p.json();setProfile(saved);if(saved.bloodGroup)setBloodGroup(saved.bloodGroup);if(saved.phone)setPhone(saved.phone);if(saved.latitude!==undefined)setLat(String(saved.latitude));if(saved.longitude!==undefined)setLon(String(saved.longitude));if(saved.consentSms!==undefined)setConsent(Boolean(saved.consentSms));}if(br.ok){const own=(await br.json()).requests||[];setBankRequests(own);const details:Record<string,any[]>={};await Promise.all(own.map(async(x:any)=>{const d=await fetch(API+`/requests/${x.requestId}`,{headers:{Authorization:t}});if(d.ok)details[x.requestId]=(await d.json()).reservations||[]}));setBankDetails(details)}}catch(e){console.error(e)}}
 useEffect(()=>{getCurrentUser().then(setUser).catch(()=>{});},[]);
 useEffect(()=>{if(user)refresh()},[user]);
 async function auth(){setBusy(true);setNotice('');try{if(mode==='signup'){await signUp({username:email,password,options:{userAttributes:{email}}});setMode('confirm');setNotice('Check your email for the verification code.');}else if(mode==='confirm'){await confirmSignUp({username:email,confirmationCode:code});setMode('signin');setNotice('Email verified. Sign in now.');}else{await signIn({username:email,password});const u=await getCurrentUser();setUser(u);}}catch(e:any){setNotice(e.message||'Authentication failed')}finally{setBusy(false)}}
 async function api(path:string,method='GET',data?:any){if(!API)throw new Error('API URL is not configured. Run configure_frontend.py after deploying the backend.');const s=await fetchAuthSession();const t=s.tokens?.idToken?.toString()||'';if(!t)throw new Error('Your session has expired. Please sign in again.');const res=await fetch(API+path,{method,headers:{'Content-Type':'application/json',Authorization:t},body:data!==undefined?JSON.stringify(data):undefined});const raw=await res.text();let j:any={};try{j=raw?JSON.parse(raw):{}}catch{j={error:raw||'Unexpected server response'}}if(!res.ok)throw new Error(j.error||`Request failed (${res.status})`);return j;}
 async function saveDonor(){try{if(!lat||!lon)throw new Error('Enter coordinates or use current location before saving.');await api('/donors','POST',{bloodGroup,phone,latitude:Number(lat),longitude:Number(lon),available:true,consentSms:consent});setNotice('Donor profile saved.');await refresh()}catch(e:any){setNotice(e.message)}}
 async function createRequest(){try{if(!hospital.trim())throw new Error('Enter the verified blood bank / hospital name.');if(!lat||!lon)throw new Error('Enter coordinates or use current location before publishing.');await api('/requests','POST',{bloodGroup,unitsRequired:Number(units),latitude:Number(lat),longitude:Number(lon),hospital,bankName:hospital,radiusKm:Number(radius),hoursOpen:24});setNotice('Urgent request created.');await refresh()}catch(e:any){setNotice(e.message)}}
 async function claim(id:string){try{await api(`/requests/${id}/claim`,'POST',{});setNotice('Your donation slot is pledged. Please wait for blood bank confirmation.');await refresh()}catch(e:any){setNotice(e.message)}}
 async function locate(){if(!navigator.geolocation){setNotice('Geolocation is unavailable in this browser.');return}navigator.geolocation.getCurrentPosition(p=>{setLat(String(p.coords.latitude));setLon(String(p.coords.longitude));setNotice('Location captured.');},()=>setNotice('Location permission was denied.'));}
 if(!user)return <main className="auth"><div className="auth-card"><div className="brand"><span className="brand-icon"><Droplets/></span><div><b>WinterDrop</b><small>Every drop matters.</small></div></div><h1>{mode==='signup'?'Join the donor network':mode==='confirm'?'Verify your email':'Welcome back'}</h1><p className="muted">Connect nearby blood donors with urgent, verified blood bank needs.</p><input placeholder="Email address" value={email} onChange={e=>setEmail(e.target.value)}/>{mode!=='confirm'&&<input type="password" placeholder="Password (10+ characters)" value={password} onChange={e=>setPassword(e.target.value)}/ >}{mode==='confirm'&&<input placeholder="Verification code" value={code} onChange={e=>setCode(e.target.value)}/>}<button className="primary full" onClick={auth} disabled={busy}>{busy?'Please wait…':mode==='signup'?'Create account':mode==='confirm'?'Verify account':'Sign in'}</button><p className="notice">{notice}</p><button className="link" onClick={()=>{setMode(mode==='signup'?'signin':'signup');setNotice('')}}>{mode==='signup'?'Already registered? Sign in':'New here? Create a donor account'}</button></div></main>;
 return <div className="shell"><header><div className="brand"><span className="brand-icon"><Droplets/></span><div><b>WinterDrop</b><small>Every drop matters.</small></div></div><div className="user"><span>{user.username}</span><button className="icon-btn" onClick={async()=>{await signOut();setUser(null)}}><LogOut size={17}/></button></div></header><section className="hero"><div><span className="eyebrow">WINTER EMERGENCY RESPONSE</span><h1>When every minute<br/>and every drop matters.</h1><p>Find urgent blood requests near you. Pledge a donation slot. Help your community respond faster.</p><div className="hero-stats"><div><b>{requests.length}</b><small>Open requests</small></div><div><b>5 km</b><small>Default matching radius</small></div><div><b>24h</b><small>Request lifetime</small></div></div></div><div className="hero-art"><HeartPulse size={118} strokeWidth={1.1}/><span>DONATE<br/>HOPE</span></div></section><main className="content"><div className="tabs"><button className={tab==='feed'?'active':''} onClick={()=>setTab('feed')}>Urgent requests</button><button className={tab==='donor'?'active':''} onClick={()=>setTab('donor')}>My donor profile</button><button className={tab==='bank'?'active':''} onClick={()=>setTab('bank')}>Blood bank</button></div>{notice&&<div className="banner">{notice}<button onClick={()=>setNotice('')}>×</button></div>}
 {tab==='feed'&&<><div className="section-head"><div><h2>Nearby urgent requests</h2><p>Only exact blood-group matches within the request radius can pledge.</p></div><button className="secondary" onClick={refresh}><RefreshCw size={16}/> Refresh</button></div><div className="grid">{requests.map(r=><article className="request" key={r.requestId}><div className="request-top"><span className="blood">{r.bloodGroup}</span><span className="open"><i/> {r.status}</span></div><h3>{r.hospital||r.bankName||'Verified blood bank'}</h3><p className="muted">Urgent blood requirement</p><div className="progress"><div><b>{r.unitsPledged||0}</b> / {r.unitsRequired} pledged units</div><div className="bar"><span style={{width:`${Math.min(100,100*(r.unitsPledged||0)/r.unitsRequired)}%`}}/></div></div><div className="request-foot"><span><MapPin size={14}/> Within {r.radiusKm} km</span><span><Clock3 size={14}/> Expires {new Date(r.expiresAt).toLocaleString()}</span></div><button className="primary full" disabled={r.status!=='OPEN'||(r.unitsPledged||0)>=r.unitsRequired} onClick={()=>claim(r.requestId)}>Pledge a donation slot</button></article>)}{requests.length===0&&<div className="empty"><Droplets size={32}/><h3>No open requests right now</h3><p>Check back soon. Your donor profile can still help us reach you when a local need arises.</p></div>}</div></>}
 {tab==='donor'&&<section className="panel"><div className="section-head"><div><h2>Donor profile</h2><p>Keep your blood group and location current.</p></div><ShieldCheck/></div><label>Blood group<select value={bloodGroup} onChange={e=>setBloodGroup(e.target.value)}>{groups.map(g=><option key={g}>{g}</option>)}</select></label><label>Phone number (international format)<input placeholder="+919876543210" value={phone} onChange={e=>setPhone(e.target.value)}/></label><label className="consent"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/> I consent to receive urgent WinterDrop SMS alerts at this number. I can withdraw consent by changing this setting or contacting the blood bank.</label><div className="two"><label>Latitude<input value={lat} onChange={e=>setLat(e.target.value)}/></label><label>Longitude<input value={lon} onChange={e=>setLon(e.target.value)}/></label></div><button className="secondary" onClick={locate}><MapPin size={16}/> Use my current location</button><p className="small muted">Location is used for distance matching. The MVP stores coordinates in the backend; never expose them publicly.</p><button className="primary" onClick={saveDonor}>Save donor profile</button>{profile?.bloodGroup&&<p className="success">Saved profile: {profile.bloodGroup}</p>}</section>}
 {tab==='bank'&&<><section className="panel bank-list"><div className="section-head"><div><h2>Your blood bank requests</h2><p>Review pledges and confirm completed donations.</p></div><button className="secondary" onClick={refresh}>Refresh</button></div>{bankRequests.length===0?<p className="muted">No requests found for this verified blood bank account.</p>:bankRequests.map((r:any)=><div className="bank-row" key={r.requestId}><div><b>{r.bloodGroup} · {r.hospital||r.bankName}</b><p className="muted">{r.unitsPledged}/{r.unitsRequired} pledged · {r.unitsConfirmed||0} confirmed · {r.status}</p></div>{(bankDetails[r.requestId]||[]).filter((x:any)=>x.status==='PLEDGED').map((x:any)=><button className="secondary confirm-btn" key={x.donorId} onClick={async()=>{try{await api(`/requests/${r.requestId}/confirm`,'POST',{donorId:x.donorId});setNotice('Donation confirmation recorded.');await refresh()}catch(e:any){setNotice(e.message)}}}>Confirm donor {x.donorId.slice(0,8)}</button>)}</div>)}</section><section className="panel"><div className="section-head"><div><h2>Create an urgent request</h2><p>Available only to accounts verified as BLOOD_BANKS by the system administrator.</p></div><ShieldCheck/></div><label>Blood group needed<select value={bloodGroup} onChange={e=>setBloodGroup(e.target.value)}>{groups.map(g=><option key={g}>{g}</option>)}</select></label><label>Blood bank / hospital name<input value={hospital} onChange={e=>setHospital(e.target.value)} placeholder="Registered blood bank name"/></label><label>Units required<input type="number" min="1" max="50" value={units} onChange={e=>setUnits(e.target.value)}/></label><label>Matching radius (km)<input type="number" min="1" max="25" value={radius} onChange={e=>setRadius(e.target.value)}/></label><div className="two"><label>Latitude<input value={lat} onChange={e=>setLat(e.target.value)}/></label><label>Longitude<input value={lon} onChange={e=>setLon(e.target.value)}/></label></div><button className="secondary" onClick={locate}><MapPin size={16}/> Use current location</button><button className="primary" onClick={createRequest}><PlusCircle size={17}/> Publish urgent request</button><p className="small muted">A request expires within 24 hours. SMS alerts are sent only to opted-in donors when AWS SMS permissions and regional registrations allow delivery.</p></section></>}
 </main><footer>WinterDrop MVP · Pledges are not confirmed donations. Blood bank staff must verify donor eligibility and record completed donations.</footer></div>
=======
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  confirmResetPassword, confirmSignUp, fetchAuthSession, getCurrentUser,
  resetPassword, resendSignUpCode, signIn, signOut, signUp,
} from 'aws-amplify/auth';
import {
  AlertCircle, Bell, CalendarClock, CheckCircle2, ChevronDown, Clock3,
  Droplets, FileText, HeartPulse, Home, LogOut, MapPin, PlusCircle,
  RefreshCw, ShieldCheck, UserRound, Users, X,
} from 'lucide-react';

type Address = {
  addressLine1: string; addressLine2: string; landmark: string;
  city: string; state: string; postalCode: string; country: string;
};
type Profile = {
  userId?: string; email?: string; fullName: string; age: number; gender: string;
  bloodGroup: string; phone: string; address: Address; canDonate: boolean;
  canRequest: boolean; available: boolean; consentSms: boolean;
};
type RequestItem = {
  requestId: string; bloodGroup: string; unitsRequired: number; unitsPledged?: number;
  unitsConfirmed?: number; acceptedCount?: number; city?: string; state?: string;
  postalCode?: string; urgency?: string; recipientAge?: number; notes?: string;
  requesterName?: string; status: string; createdAt: string; expiresAt: string;
  address?: Address; locationMatch?: string;
};
type RequestResponse = {
  requestId: string; responderId: string; responderName: string; bloodGroup: string;
  status: string; createdAt: string; updatedAt?: string;
};
type Visit = {
  visitId: string; requestId: string; donorId: string; requesterUserId: string;
  visitType: string; visitDate: string; visitWindow: string; status: string;
  requesterName?: string; requesterPhone?: string; address?: Address; createdAt: string;
};
type NotificationItem = {
  notificationId: string; requestId?: string; visitId?: string; notificationType?: string;
  title?: string; message?: string; bloodGroup?: string; bankName?: string;
  createdAt: string; status: 'UNREAD' | 'READ';
};
type BankApplication = {
  applicationId: string; bankName: string; registrationNumber: string; address: string;
  contactPhone: string; status: string; createdAt: string;
};
type Tab = 'feed' | 'newRequest' | 'myRequests' | 'profile' | 'alerts' | 'visits' | 'technician' | 'bank' | 'admin';
type AuthMode = 'signin' | 'signup' | 'confirm' | 'forgot' | 'reset';

const API = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '');
const BLOOD_GROUPS = ['O-', 'O+', 'A-', 'A+', 'B-', 'B+', 'AB-', 'AB+'];
const GENDERS = [
  { value: 'WOMAN', label: 'Woman' }, { value: 'MAN', label: 'Man' },
  { value: 'NON_BINARY', label: 'Non-binary' }, { value: 'OTHER', label: 'Other' },
  { value: 'PREFER_NOT_TO_SAY', label: 'Prefer not to say' },
];
const VISIT_TYPES = [
  { value: 'HOME_SAMPLE_COLLECTION', label: 'Home visit for preliminary sample collection', detail: 'Only where a licensed partner offers it. This is not a home blood-donation service.' },
  { value: 'BLOOD_CENTRE_APPOINTMENT', label: 'Appointment at a registered blood centre', detail: 'A verified centre coordinates screening and donation at its facility.' },
  { value: 'HOSPITAL_COORDINATION', label: 'Coordinate at a hospital', detail: 'A verified team coordinates with the treating hospital.' },
];
const VISIT_WINDOWS = ['08:00-11:00', '11:00-14:00', '14:00-17:00', '17:00-20:00'];
const MAX_BANK_FILE_BYTES = 5 * 1024 * 1024;
const MIME_BY_EXTENSION: Record<string, string> = { pdf: 'application/pdf', png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg' };
const emptyAddress: Address = { addressLine1: '', addressLine2: '', landmark: '', city: '', state: '', postalCode: '', country: 'India' };
const emptyProfile: Profile = { fullName: '', age: 18, gender: 'PREFER_NOT_TO_SAY', bloodGroup: 'O-', phone: '', address: { ...emptyAddress }, canDonate: true, canRequest: true, available: true, consentSms: false };

function friendlyError(error: unknown): string {
  const message = error instanceof Error ? error.message : String(error || 'Unexpected error');
  if (/NotAuthorizedException/i.test(message)) return 'Your session may have expired. Please sign in again.';
  if (/UserNotConfirmedException/i.test(message)) return 'Verify your email address before signing in.';
  if (/UsernameExistsException/i.test(message)) return 'An account with this email already exists. Sign in instead.';
  if (/InvalidPasswordException/i.test(message)) return 'Use at least 10 characters with uppercase, lowercase and a number.';
  if (/CodeMismatchException/i.test(message)) return 'The verification code is incorrect. Check the latest email and try again.';
  return message;
}
function formatDate(value?: string) { return value ? new Date(value).toLocaleString() : 'Not set'; }
function addressLabel(address?: Partial<Address>) {
  if (!address) return 'Address not provided';
  return [address.addressLine1, address.addressLine2, address.city, address.state, address.postalCode].filter(Boolean).join(', ');
}

export default function App() {
  const [user, setUser] = useState<any>(null);
  const [groups, setGroups] = useState<string[]>([]);
  const [authMode, setAuthMode] = useState<AuthMode>('signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [code, setCode] = useState('');
  const [notice, setNotice] = useState('');
  const [noticeKind, setNoticeKind] = useState<'error' | 'success' | 'info'>('info');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState<Tab>('feed');
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [profileForm, setProfileForm] = useState<Profile>({ ...emptyProfile, address: { ...emptyAddress } });
  const [requests, setRequests] = useState<RequestItem[]>([]);
  const [myRequests, setMyRequests] = useState<RequestItem[]>([]);
  const [responsesByRequest, setResponsesByRequest] = useState<Record<string, RequestResponse[]>>({});
  const [visits, setVisits] = useState<Visit[]>([]);
  const [techQueue, setTechQueue] = useState<Visit[]>([]);
  const [assignedVisits, setAssignedVisits] = useState<Visit[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [myApplications, setMyApplications] = useState<BankApplication[]>([]);
  const [pendingApplications, setPendingApplications] = useState<BankApplication[]>([]);
  const [bankName, setBankName] = useState('');
  const [registrationNumber, setRegistrationNumber] = useState('');
  const [bankAddress, setBankAddress] = useState('');
  const [bankPhone, setBankPhone] = useState('');
  const [bankDocument, setBankDocument] = useState<File | null>(null);

  const [requestBloodGroup, setRequestBloodGroup] = useState('O-');
  const [requestUnits, setRequestUnits] = useState('1');
  const [requestUrgency, setRequestUrgency] = useState('URGENT');
  const [recipientAge, setRecipientAge] = useState('');
  const [requestNotes, setRequestNotes] = useState('');
  const [requestAddress, setRequestAddress] = useState<Address>({ ...emptyAddress });
  const [selectedOffer, setSelectedOffer] = useState<{ request: RequestItem; offer: RequestResponse } | null>(null);
  const [rescheduleVisit, setRescheduleVisit] = useState<Visit | null>(null);
  const [visitType, setVisitType] = useState('HOME_SAMPLE_COLLECTION');
  const [visitDate, setVisitDate] = useState(() => new Date(Date.now() + 86400000).toISOString().slice(0, 10));
  const [visitWindow, setVisitWindow] = useState(VISIT_WINDOWS[0]);

  const isBank = groups.includes('BLOOD_BANKS');
  const isAdmin = groups.includes('ADMINS');
  const isLabTech = groups.includes('LAB_TECHS');
  const unreadCount = notifications.filter(item => item.status === 'UNREAD').length;

  const showNotice = (message: string, kind: 'error' | 'success' | 'info' = 'info') => { setNotice(message); setNoticeKind(kind); };
  const getToken = useCallback(async () => {
    const session = await fetchAuthSession();
    return session.tokens?.idToken?.toString() || '';
  }, []);
  const api = useCallback(async (path: string, method = 'GET', data?: unknown) => {
    if (!API) throw new Error('API URL is not configured. Run the deployment configuration script.');
    const token = await getToken();
    if (!token) throw new Error('Your session has expired. Please sign in again.');
    const result = await fetch(`${API}${path}`, {
      method,
      headers: { Authorization: token, ...(data !== undefined ? { 'Content-Type': 'application/json' } : {}) },
      body: data !== undefined ? JSON.stringify(data) : undefined,
    });
    const raw = await result.text();
    let payload: any = {};
    try { payload = raw ? JSON.parse(raw) : {}; } catch { payload = { error: raw || 'Invalid server response' }; }
    if (!result.ok) throw new Error(payload.error || `Request failed (${result.status})`);
    return payload;
  }, [getToken]);

  const setProfileField = (key: keyof Profile, value: any) => setProfileForm(current => ({ ...current, [key]: value }));
  const setAddressField = (key: keyof Address, value: string) => setProfileForm(current => ({ ...current, address: { ...current.address, [key]: value } }));
  const setRequestAddressField = (key: keyof Address, value: string) => setRequestAddress(current => ({ ...current, [key]: value }));

  const loadSession = useCallback(async () => {
    try {
      const currentUser = await getCurrentUser();
      const session = await fetchAuthSession();
      const tokenGroups = session.tokens?.idToken?.payload?.['cognito:groups'];
      const nextGroups = Array.isArray(tokenGroups) ? tokenGroups.map(String) : typeof tokenGroups === 'string' ? tokenGroups.split(',') : [];
      setUser(currentUser);
      setGroups(nextGroups);
      // Preserve signup details across email verification, sign-in and page refreshes.
      const pendingProfile = sessionStorage.getItem('winterdrop.pendingProfile');
      if (pendingProfile) {
        try {
          const draft = JSON.parse(pendingProfile);
          const signedInEmail = String(currentUser.username || '').toLowerCase();
          if (draft.signupEmail && signedInEmail && draft.signupEmail !== signedInEmail) {
            sessionStorage.removeItem('winterdrop.pendingProfile');
          } else {
            setProfileForm({ ...emptyProfile, ...draft, address: { ...emptyAddress, ...(draft.address || {}) } });
          }
        } catch {
          sessionStorage.removeItem('winterdrop.pendingProfile');
        }
      }
    } catch { setUser(null); setGroups([]); }
  }, []);

  const refresh = useCallback(async (quiet = false) => {
    if (!user) return;
    if (!quiet) setLoading(true);
    const tasks: Promise<any>[] = [
      api('/profile/me'), api('/requests'), api('/requests/mine'), api('/notifications/me'),
      api('/lab-visits/me'), api('/banks/applications/me'),
    ];
    if (isBank) tasks.push(api('/banks/requests'));
    if (isAdmin) tasks.push(api('/admin/bank-applications'));
    if (isLabTech) { tasks.push(api('/lab-visits/queue')); tasks.push(api('/lab-visits/assigned')); }
    try {
      const results = await Promise.allSettled(tasks);
      const read = (index: number) => results[index].status === 'fulfilled' ? (results[index] as PromiseFulfilledResult<any>).value : null;
      const prof = read(0);
      const feed = read(1);
      const mine = read(2);
      const alerts = read(3);
      const myVisits = read(4);
      const applications = read(5);
      if (prof && prof.userId) {
        const normalized: Profile = { ...emptyProfile, ...prof, address: { ...emptyAddress, ...(prof.address || {}) } };
        setProfile(normalized); setProfileForm(normalized);
        setRequestAddress(current => current.addressLine1 ? current : { ...normalized.address });
        setRequestBloodGroup(normalized.bloodGroup || 'O-');
      } else if (prof) { setProfile(null); }
      if (feed) setRequests(feed.requests || []);
      if (mine) setMyRequests(mine.requests || []);
      if (alerts) setNotifications(alerts.notifications || []);
      if (myVisits) setVisits(myVisits.visits || []);
      if (applications) setMyApplications(applications.applications || []);
      let nextIndex = 6;
      if (isBank) nextIndex++;
      if (isAdmin) {
        const adminData = read(nextIndex++);
        if (adminData) setPendingApplications(adminData.applications || []);
      } else setPendingApplications([]);
      if (isLabTech) {
        const queue = read(nextIndex++);
        const assigned = read(nextIndex++);
        if (queue) setTechQueue(queue.visits || []);
        if (assigned) setAssignedVisits(assigned.visits || []);
      } else { setTechQueue([]); setAssignedVisits([]); }
      const nextResponses: Record<string, RequestResponse[]> = {};
      await Promise.all((mine?.requests || []).map(async (request: RequestItem) => {
        try { const data = await api(`/requests/${request.requestId}/responses`); nextResponses[request.requestId] = data.responses || []; }
        catch { nextResponses[request.requestId] = []; }
      }));
      setResponsesByRequest(nextResponses);
      const failed = results.findIndex(item => item.status === 'rejected');
      if (failed >= 0 && !quiet) {
        const failure = results[failed] as PromiseRejectedResult;
        showNotice(`Some information could not be refreshed: ${friendlyError(failure.reason)}`, 'error');
      }
    } catch (error) { if (!quiet) showNotice(friendlyError(error), 'error'); }
    finally { if (!quiet) setLoading(false); }
  }, [api, isAdmin, isBank, isLabTech, user]);

  useEffect(() => { void loadSession(); }, [loadSession]);
  useEffect(() => { if (user) void refresh(false); }, [user, groups, refresh]);
  useEffect(() => {
    if (!user) return;
    const timer = window.setInterval(async () => {
      try { const result = await api('/notifications/me'); setNotifications(result.notifications || []); }
      catch { /* Keep last successful alert list during temporary outages. */ }
    }, 30000);
    return () => window.clearInterval(timer);
  }, [api, user]);

  async function handleAuth() {
    setBusy(true); showNotice('');
    try {
      const normalizedEmail = email.trim().toLowerCase();
      if (!normalizedEmail) throw new Error('Enter your email address.');
      if (authMode === 'signup') {
        if (password.length < 10 || !/[A-Z]/.test(password) || !/[a-z]/.test(password) || !/[0-9]/.test(password) || /^\s|\s$/.test(password)) throw new Error('Password must be at least 10 characters, include uppercase, lowercase and a number, and have no leading/trailing spaces.');
        if (!profileForm.fullName.trim() || profileForm.fullName.trim().length > 100) throw new Error('Enter your full name (maximum 100 characters).');
        if (!Number.isInteger(Number(profileForm.age)) || Number(profileForm.age) < 13 || Number(profileForm.age) > 120) throw new Error('Enter an age between 13 and 120.');
        if (!BLOOD_GROUPS.includes(profileForm.bloodGroup)) throw new Error('Choose a valid blood group.');
        if (!GENDERS.some(item => item.value === profileForm.gender)) throw new Error('Choose a valid gender option.');
        if (!/^\+[1-9]\d{7,14}$/.test(profileForm.phone.trim())) throw new Error('Enter phone in international format, e.g. +919876543210.');
        const regAddress = profileForm.address;
        if (!regAddress.addressLine1.trim() || !regAddress.city.trim() || !regAddress.state.trim() || !/^[A-Za-z0-9-]{4,12}$/.test(regAddress.postalCode.trim())) throw new Error('Complete address line 1, city, state and a valid PIN/postal code.');
        if (!profileForm.canDonate && !profileForm.canRequest) throw new Error('Choose whether you may donate, request blood, or both.');
        const profileDraft = { ...profileForm, signupEmail: normalizedEmail, fullName: profileForm.fullName.trim(), phone: profileForm.phone.trim(), address: regAddress };
        sessionStorage.setItem('winterdrop.pendingProfile', JSON.stringify(profileDraft));
        await signUp({ username: normalizedEmail, password, options: { userAttributes: { email: normalizedEmail, phone_number: profileDraft.phone } } });
        setAuthMode('confirm'); showNotice('We sent a verification code to your email. Verify it, then sign in to finish your profile.', 'success');
      } else if (authMode === 'confirm') {
        await confirmSignUp({ username: normalizedEmail, confirmationCode: code.trim() });
        setAuthMode('signin'); showNotice('Email verified. Sign in to finish setting up your profile.', 'success');
      } else if (authMode === 'forgot') {
        await resetPassword({ username: normalizedEmail }); setAuthMode('reset'); showNotice('Password reset code sent. Check your email.', 'success');
      } else if (authMode === 'reset') {
        await confirmResetPassword({ username: normalizedEmail, confirmationCode: code.trim(), newPassword: password });
        setAuthMode('signin'); setPassword(''); setCode(''); showNotice('Password updated. Sign in with your new password.', 'success');
      } else {
        await signIn({ username: normalizedEmail, password });
        // Establish the authenticated UI before attempting to save the pending profile.
        // If the API is temporarily unavailable, the user remains signed in and can retry
        // from the Profile tab instead of being stranded on the login screen.
        await loadSession();
        const pendingProfile = sessionStorage.getItem('winterdrop.pendingProfile');
        if (pendingProfile) {
          try {
            const draft = JSON.parse(pendingProfile);
            if (draft.signupEmail && draft.signupEmail !== normalizedEmail) {
              sessionStorage.removeItem('winterdrop.pendingProfile');
              showNotice('Signed in. A pending profile draft for a different email was discarded; please complete Profile.', 'info');
            } else {
              const { signupEmail: _signupEmail, ...profilePayload } = draft;
              await api('/profile', 'POST', profilePayload);
              sessionStorage.removeItem('winterdrop.pendingProfile');
              showNotice('Signed in and your registration profile has been saved.', 'success');
            }
          } catch (profileError) {
            showNotice(`You are signed in, but your profile could not be saved yet: ${friendlyError(profileError)} Open Profile and save again.`, 'error');
          }
        } else {
          showNotice('Signed in successfully.', 'success');
        }
      }
    } catch (error) { showNotice(friendlyError(error), 'error'); }
    finally { setBusy(false); }
  }

  async function handleResendCode() {
    setBusy(true);
    try { await resendSignUpCode({ username: email.trim().toLowerCase() }); showNotice('A new verification code has been sent.', 'success'); }
    catch (error) { showNotice(friendlyError(error), 'error'); } finally { setBusy(false); }
  }
  async function handleSignOut() {
    setBusy(true);
    try {
      await signOut();
      sessionStorage.removeItem('winterdrop.pendingProfile');
      setUser(null); setGroups([]); setProfile(null); setProfileMenuOpen(false); setTab('feed');
      // Clear account-specific state so a second user in the same browser tab
      // cannot briefly see the previous user's requests, alerts or appointments.
      setProfileForm({ ...emptyProfile, address: { ...emptyAddress } });
      setRequests([]); setMyRequests([]); setResponsesByRequest({}); setVisits([]);
      setTechQueue([]); setAssignedVisits([]); setNotifications([]);
      setMyApplications([]); setPendingApplications([]); setSelectedOffer(null); setRescheduleVisit(null);
      setEmail(''); setPassword(''); setCode('');
    } catch (error) { showNotice(friendlyError(error), 'error'); } finally { setBusy(false); }
  }
  async function saveProfile() {
    setBusy(true);
    try {
      if (!profileForm.fullName.trim()) throw new Error('Enter your full name.');
      if (!Number.isInteger(Number(profileForm.age)) || Number(profileForm.age) < 13 || Number(profileForm.age) > 120) throw new Error('Enter a valid age.');
      if (!BLOOD_GROUPS.includes(profileForm.bloodGroup)) throw new Error('Choose a valid blood group.');
      if (!GENDERS.some(item => item.value === profileForm.gender)) throw new Error('Choose a valid gender option.');
      if (!/^\+[1-9]\d{7,14}$/.test(profileForm.phone.trim())) throw new Error('Enter phone in international format, e.g. +919876543210.');
      const address = profileForm.address;
      if (!address.addressLine1.trim() || !address.city.trim() || !address.state.trim() || !/^[A-Za-z0-9-]{4,12}$/.test(address.postalCode.trim())) throw new Error('Complete address line 1, city, state and a valid PIN/postal code.');
      if (!profileForm.canDonate && !profileForm.canRequest) throw new Error('Choose whether you may donate, request blood, or both.');
      await api('/profile', 'POST', profileForm);
      sessionStorage.removeItem('winterdrop.pendingProfile');
      showNotice('Profile saved successfully.', 'success');
      await refresh(true);
    } catch (error) { showNotice(friendlyError(error), 'error'); } finally { setBusy(false); }
  }
  async function createRequest() {
    setBusy(true);
    try {
      const data = {
        bloodGroup: requestBloodGroup, unitsRequired: Number(requestUnits), urgency: requestUrgency,
        recipientAge: recipientAge.trim() ? Number(recipientAge) : undefined,
        notes: requestNotes.trim(), address: requestAddress, hoursOpen: 24,
      };
      if (!requestAddress.addressLine1.trim() || !requestAddress.city.trim() || !requestAddress.state.trim() || !requestAddress.postalCode.trim()) throw new Error('Complete the request address before submitting.');
      if (!Number.isInteger(data.unitsRequired) || data.unitsRequired < 1 || data.unitsRequired > 10) throw new Error('Units required must be between 1 and 10.');
      if (data.recipientAge !== undefined && (!Number.isInteger(data.recipientAge) || data.recipientAge < 0 || data.recipientAge > 120)) throw new Error('Enter a valid recipient age.');
      const result = await api('/requests', 'POST', data);
      showNotice(`Blood request created. ${result.notificationsQueued ? 'Matching donor alerts have been queued.' : 'It is visible to matching donors; notification queue status should be checked.'}`, result.notificationsQueued ? 'success' : 'info');
      setRequestNotes(''); setRecipientAge(''); setTab('myRequests'); await refresh(true);
    } catch (error) { showNotice(friendlyError(error), 'error'); } finally { setBusy(false); }
  }
  async function respondToRequest(requestId: string, decision: 'ACCEPT' | 'DECLINE') {
    setBusy(true);
    try {
      await api(`/requests/${requestId}/respond`, 'POST', { decision });
      showNotice(decision === 'ACCEPT' ? 'Your interest was sent. The requester has been notified.' : 'You declined this request. It has been removed from your action queue.', 'success');
      await refresh(true);
    } catch (error) { showNotice(friendlyError(error), 'error'); } finally { setBusy(false); }
  }
  async function decideOffer(request: RequestItem, offer: RequestResponse, decision: 'ACCEPT' | 'DECLINE') {
    if (decision === 'DECLINE') {
      setBusy(true);
      try { await api(`/requests/${request.requestId}/responses/${offer.responderId}/decision`, 'POST', { decision }); showNotice('Donor offer declined. The request remains open for other donors.', 'success'); await refresh(true); }
      catch (error) { showNotice(friendlyError(error), 'error'); } finally { setBusy(false); }
      return;
    }
    setSelectedOffer({ request, offer });
    setVisitType('HOME_SAMPLE_COLLECTION');
    setVisitDate(new Date(Date.now() + 86400000).toISOString().slice(0, 10));
    setVisitWindow(VISIT_WINDOWS[0]);
  }
  async function confirmOfferAndVisit() {
    if (!selectedOffer) return;
    setBusy(true);
    try {
      await api(`/requests/${selectedOffer.request.requestId}/responses/${selectedOffer.offer.responderId}/decision`, 'POST', { decision: 'ACCEPT', visitType, visitDate, visitWindow });
      showNotice('Donor offer accepted. Your appointment request has been sent to verified technicians.', 'success');
      setSelectedOffer(null); await refresh(true);
    } catch (error) { showNotice(friendlyError(error), 'error'); } finally { setBusy(false); }
  }
  async function decideVisit(visitId: string, decision: 'ACCEPT' | 'DECLINE') {
    setBusy(true);
    try { await api(`/lab-visits/${visitId}/decision`, 'POST', { decision }); showNotice(decision === 'ACCEPT' ? 'Visit assigned to you.' : 'Visit declined and requester notified. The requester can choose another option.', 'success'); await refresh(true); }
    catch (error) { showNotice(friendlyError(error), 'error'); } finally { setBusy(false); }
  }
  async function rescheduleAppointment() {
    if (!rescheduleVisit) return;
    setBusy(true);
    try {
      await api(`/lab-visits/${rescheduleVisit.visitId}/reschedule`, 'POST', { visitType, visitDate, visitWindow });
      setRescheduleVisit(null);
      showNotice('Appointment options updated and returned to the verified technician queue.', 'success');
      await refresh(true);
    } catch (error) { showNotice(friendlyError(error), 'error'); } finally { setBusy(false); }
  }
  async function markNotificationRead(notificationId: string) {
    try {
      await api(`/notifications/${encodeURIComponent(notificationId)}/read`, 'POST', {});
      setNotifications(current => current.map(item => item.notificationId === notificationId ? { ...item, status: 'READ' } : item));
    } catch (error) { showNotice(friendlyError(error), 'error'); }
  }

  async function submitBankApplication() {
    setBusy(true);
    try {
      if (!bankName.trim() || !registrationNumber.trim() || !bankAddress.trim()) throw new Error('Complete all institution details.');
      if (!/^\+[1-9]\d{7,14}$/.test(bankPhone.trim())) throw new Error('Enter the contact number in international format, e.g. +919876543210.');
      if (!bankDocument) throw new Error('Upload the blood bank registration document (PDF, PNG or JPEG, max 5 MB).');
      if (bankDocument.size < 1 || bankDocument.size > MAX_BANK_FILE_BYTES) throw new Error('The document must be smaller than 5 MB.');
      const extension = bankDocument.name.split('.').pop()?.toLowerCase() || '';
      const contentType = MIME_BY_EXTENSION[extension]; if (!contentType) throw new Error('Only PDF, PNG and JPEG files are accepted.');
      const signed = await api('/banks/applications/upload-url', 'POST', { fileName: bankDocument.name, contentType, sizeBytes: bankDocument.size });
      const form = new FormData(); Object.entries(signed.upload.fields as Record<string, string>).forEach(([key, value]) => form.append(key, value)); form.append('file', bankDocument);
      const uploadResponse = await fetch(signed.upload.url, { method: 'POST', body: form });
      if (!uploadResponse.ok) throw new Error(`Document upload failed (${uploadResponse.status}).`);
      await api('/banks/applications', 'POST', { bankName: bankName.trim(), registrationNumber: registrationNumber.trim(), address: bankAddress.trim(), contactPhone: bankPhone.trim(), documentKey: signed.fileKey });
      setBankDocument(null); const fileInput = document.getElementById('bank-document') as HTMLInputElement | null; if (fileInput) fileInput.value = '';
      showNotice('Application and document submitted. An administrator must verify the institution.', 'success'); await refresh(true);
    } catch (error) { showNotice(friendlyError(error), 'error'); } finally { setBusy(false); }
  }
  async function reviewApplication(applicationId: string, action: 'approve' | 'reject') {
    if (!window.confirm(`Are you sure you want to ${action} this institution?`)) return;
    setBusy(true);
    try { await api(`/admin/bank-applications/${applicationId}/${action}`, 'POST', {}); showNotice(action === 'approve' ? 'Blood bank approved. It must sign out and sign in again to refresh its role.' : 'Application rejected.', 'success'); await refresh(true); }
    catch (error) { showNotice(friendlyError(error), 'error'); } finally { setBusy(false); }
  }
  async function openApplicationDocument(applicationId: string) {
    const child = window.open('about:blank', '_blank');
    try { const result = await api(`/admin/bank-applications/${applicationId}/document-url`); if (!result.url) throw new Error('Document URL was not returned.'); if (child) { child.opener = null; child.location.href = result.url; } else window.location.assign(result.url); }
    catch (error) { child?.close(); showNotice(friendlyError(error), 'error'); }
  }

  const myUnreadAlerts = useMemo(() => notifications.filter(item => item.status === 'UNREAD'), [notifications]);
  const activeApplications = useMemo(() => myApplications.filter(item => item.status === 'PENDING' || item.status === 'APPROVED'), [myApplications]);
  const profileComplete = Boolean(profile?.fullName && profile?.age && profile?.bloodGroup && profile?.phone && profile?.address?.addressLine1 && profile?.address?.city && profile?.address?.state && profile?.address?.postalCode);
  const canCreateRequest = Boolean(profileComplete && profile?.canRequest);

  if (!user) {
    const authTitle: Record<AuthMode, string> = { signin: 'Welcome back', signup: 'Create your WinterDrop account', confirm: 'Verify your email', forgot: 'Reset your password', reset: 'Choose a new password' };
    return (
      <main className="auth">
        <div className="auth-card auth-card-wide">
          <div className="brand"><span className="brand-icon"><Droplets /></span><div><b>WinterDrop</b><small>Every drop matters.</small></div></div>
          <h1>{authTitle[authMode]}</h1>
          <p className="muted">Request blood, respond to nearby needs, and coordinate follow-up with verified providers.</p>
          <label>Email address<input type="email" autoComplete="email" value={email} onChange={event => setEmail(event.target.value)} placeholder="you@example.com" /></label>
          {authMode !== 'confirm' && authMode !== 'forgot' && <label>{authMode === 'reset' ? 'New password' : 'Password'}<input type="password" autoComplete={authMode === 'signin' ? 'current-password' : 'new-password'} value={password} onChange={event => setPassword(event.target.value)} placeholder="At least 10 characters" /></label>}
          {authMode === 'signup' && <>
            <div className="form-divider"><span>Personal details</span></div>
            <div className="two"><label>Full name<input value={profileForm.fullName} onChange={event => setProfileField('fullName', event.target.value)} placeholder="Your full name" /></label><label>Age<input type="number" min="13" max="120" value={profileForm.age} onChange={event => setProfileField('age', Number(event.target.value))} /></label></div>
            <div className="two"><label>Gender<select value={profileForm.gender} onChange={event => setProfileField('gender', event.target.value)}>{GENDERS.map(g => <option key={g.value} value={g.value}>{g.label}</option>)}</select></label><label>Blood group<select value={profileForm.bloodGroup} onChange={event => setProfileField('bloodGroup', event.target.value)}>{BLOOD_GROUPS.map(g => <option key={g}>{g}</option>)}</select></label></div>
            <label>Phone number<input value={profileForm.phone} onChange={event => setProfileField('phone', event.target.value)} placeholder="+919876543210" /></label>
            <div className="form-divider"><span>Address</span></div>
            <label>Address line 1<input value={profileForm.address.addressLine1} onChange={event => setAddressField('addressLine1', event.target.value)} placeholder="House / flat, street" /></label>
            <label>Address line 2 (optional)<input value={profileForm.address.addressLine2} onChange={event => setAddressField('addressLine2', event.target.value)} placeholder="Apartment, area, locality" /></label>
            <label>Landmark (optional)<input value={profileForm.address.landmark} onChange={event => setAddressField('landmark', event.target.value)} placeholder="Nearby landmark" /></label>
            <div className="two"><label>City<input value={profileForm.address.city} onChange={event => setAddressField('city', event.target.value)} /></label><label>State<input value={profileForm.address.state} onChange={event => setAddressField('state', event.target.value)} /></label></div>
            <div className="two"><label>PIN / postal code<input value={profileForm.address.postalCode} onChange={event => setAddressField('postalCode', event.target.value)} /></label><label>Country<input value={profileForm.address.country} onChange={event => setAddressField('country', event.target.value)} /></label></div>
            <div className="check-row"><label className="check-label"><input type="checkbox" checked={profileForm.canDonate} onChange={event => setProfileField('canDonate', event.target.checked)} /> I may be available to donate, subject to blood-bank eligibility checks.</label><label className="check-label"><input type="checkbox" checked={profileForm.canRequest} onChange={event => setProfileField('canRequest', event.target.checked)} /> I want to be able to request blood for myself or someone I care for.</label></div>
          </>}
          {(authMode === 'confirm' || authMode === 'reset') && <label>Verification code<input inputMode="numeric" value={code} onChange={event => setCode(event.target.value)} placeholder="Enter the code sent to your email" /></label>}
          <button className="primary full" onClick={handleAuth} disabled={busy}>{busy ? 'Please wait…' : authMode === 'signup' ? 'Create account' : authMode === 'confirm' ? 'Verify email' : authMode === 'forgot' ? 'Send reset code' : authMode === 'reset' ? 'Update password' : 'Sign in'}</button>
          {notice && <p className={`notice ${noticeKind}`}>{notice}</p>}
          {authMode === 'confirm' && <button className="link" onClick={handleResendCode} disabled={busy}>Resend verification code</button>}
          {authMode === 'signin' && <button className="link" onClick={() => { setAuthMode('forgot'); showNotice(''); }}>Forgot password?</button>}
          <button className="link" onClick={() => { setAuthMode(authMode === 'signup' ? 'signin' : 'signup'); setCode(''); showNotice(''); }}>{authMode === 'signup' ? 'Already registered? Sign in' : 'New here? Create an account'}</button>
          {(authMode === 'forgot' || authMode === 'reset') && <button className="link" onClick={() => { setAuthMode('signin'); setCode(''); showNotice(''); }}>Back to sign in</button>}
        </div>
      </main>
    );
  }

  return (
    <div className="shell">
      <header className="app-header">
        <div className="brand"><span className="brand-icon"><Droplets /></span><div><b>WinterDrop</b><small>Every drop matters.</small></div></div>
        <div className="header-actions">
          <button className="header-alert" onClick={() => setTab('alerts')} aria-label="Alerts"><Bell size={18} /><span>Alerts</span>{unreadCount > 0 && <i>{unreadCount}</i>}</button>
          <div className="profile-menu-wrap">
            <button className="profile-menu-button" onClick={() => setProfileMenuOpen(value => !value)}><UserRound size={17} /><span>Profile</span><ChevronDown size={14} /></button>
            {profileMenuOpen && <div className="profile-dropdown"><div className="dropdown-user"><b>{profile?.fullName || user.username}</b><small>{user.username}</small></div><button onClick={() => { setTab('profile'); setProfileMenuOpen(false); }}><UserRound size={15} /> My profile</button><button onClick={() => { void handleSignOut(); }}><LogOut size={15} /> Log out</button></div>}
          </div>
        </div>
      </header>

      <section className="hero">
        <div><span className="eyebrow">WINTER EMERGENCY RESPONSE</span><h1>When every minute<br />and every drop matters.</h1><p>Request blood, respond to nearby needs, and coordinate the next step with verified care providers.</p><div className="hero-stats"><div><b>{requests.length}</b><small>Matching requests</small></div><div><b>{myRequests.length}</b><small>Your requests</small></div><div><b>{unreadCount}</b><small>Unread alerts</small></div></div></div>
        <div className="hero-art"><HeartPulse size={118} strokeWidth={1.1} /><span>DONATE<br />HOPE</span></div>
      </section>

      {!profileComplete && <div className="profile-warning"><AlertCircle size={17} /> Complete your profile, including your address and PIN code, before creating requests or responding as a donor. <button onClick={() => setTab('profile')}>Complete profile</button></div>}
      {notice && <div className={`global-notice ${noticeKind}`}><span>{notice}</span><button onClick={() => showNotice('')}><X size={16} /></button></div>}

      <main className="content">
        <nav className="tabs">
          <button className={tab === 'feed' ? 'active' : ''} onClick={() => setTab('feed')}>Find blood requests</button>
          <button className={tab === 'newRequest' ? 'active' : ''} onClick={() => setTab('newRequest')}>Request blood</button>
          <button className={tab === 'myRequests' ? 'active' : ''} onClick={() => setTab('myRequests')}>My requests</button>
          <button className={tab === 'visits' ? 'active' : ''} onClick={() => setTab('visits')}>Appointments</button>
          <button className={tab === 'alerts' ? 'active' : ''} onClick={() => setTab('alerts')}>Alerts {unreadCount > 0 ? `(${unreadCount})` : ''}</button>
          <button className={tab === 'profile' ? 'active' : ''} onClick={() => setTab('profile')}>Profile</button>
          {isLabTech && <button className={tab === 'technician' ? 'active' : ''} onClick={() => setTab('technician')}>Lab technician</button>}
          <button className={tab === 'bank' ? 'active' : ''} onClick={() => setTab('bank')}>Blood bank</button>
          {isAdmin && <button className={tab === 'admin' ? 'active' : ''} onClick={() => setTab('admin')}>Admin</button>}
        </nav>

        {tab === 'feed' && <>
          <div className="section-head"><div><h2>Requests in your locality</h2><p>Only requests matching your blood group and same PIN code/city are shown.</p></div><button className="secondary" onClick={() => refresh()} disabled={loading}><RefreshCw size={16} /> Refresh</button></div>
          {!profile?.canDonate && <div className="empty"><Droplets size={32} /><h3>Enable donor availability</h3><p>Open Profile and select that you may be available to donate. Blood-bank staff will determine eligibility.</p><button className="primary" onClick={() => setTab('profile')}>Update profile</button></div>}
          {profile?.canDonate && <div className="grid">{requests.map(request => <article className="request" key={request.requestId}>
            <div className="request-top"><span className="blood">{request.bloodGroup}</span><span className="status-chip">{request.urgency || 'OPEN'}</span></div>
            <h3>Blood needed · {request.unitsRequired} unit{request.unitsRequired === 1 ? '' : 's'}</h3>
            <p className="muted">{request.city}, {request.state} · PIN {request.postalCode}</p>
            {request.recipientAge !== undefined && request.recipientAge >= 0 && <p className="muted">Recipient age: {request.recipientAge}</p>}
            <div className="request-foot"><span><Clock3 size={14} /> Expires {formatDate(request.expiresAt)}</span><span><MapPin size={14} /> Same PIN code and city</span></div>
            {request.notes && <p className="small muted">{request.notes}</p>}
            <div className="response-actions"><button className="primary" disabled={busy} onClick={() => respondToRequest(request.requestId, 'ACCEPT')}>I'm interested</button><button className="secondary" disabled={busy} onClick={() => respondToRequest(request.requestId, 'DECLINE')}>Decline</button></div>
          </article>)}{requests.length === 0 && <div className="empty"><Droplets size={32} /><h3>No matching requests right now</h3><p>New requests in your PIN code and city will appear here when they match your registered blood group.</p></div>}</div>}
        </>}

        {tab === 'newRequest' && <section className="panel wide-panel form-panel"><div className="section-head"><div><h2>Create a blood request</h2><p>Registered users can request blood for themselves or someone they care for.</p></div><PlusCircle /></div>
          <div className="two"><label>Blood group needed<select value={requestBloodGroup} onChange={event => setRequestBloodGroup(event.target.value)}>{BLOOD_GROUPS.map(group => <option key={group}>{group}</option>)}</select></label><label>Units required<input type="number" min="1" max="10" value={requestUnits} onChange={event => setRequestUnits(event.target.value)} /></label></div>
          <div className="two"><label>Urgency<select value={requestUrgency} onChange={event => setRequestUrgency(event.target.value)}><option value="STANDARD">Standard</option><option value="URGENT">Urgent</option><option value="CRITICAL">Critical</option></select></label><label>Recipient age (optional)<input type="number" min="0" max="120" value={recipientAge} onChange={event => setRecipientAge(event.target.value)} placeholder="Age in years" /></label></div>
          <label>Additional context (optional)<textarea rows={3} maxLength={300} value={requestNotes} onChange={event => setRequestNotes(event.target.value)} placeholder="Share non-sensitive coordination details. Do not enter patient name, diagnosis or medical records." /></label>
          <div className="form-divider"><span>Where is blood needed?</span></div>
          <AddressFields value={requestAddress} onChange={setRequestAddressField} />
          <p className="small muted">Matching currently uses the same postal code and city. Full street address is kept private and is shared only with the requester and an assigned verified technician when a visit is accepted.</p>
          {!profile?.canRequest && <p className="small muted">Enable “I can create blood requests” in your Profile to submit a request.</p>}
          <button className="primary" disabled={busy || !canCreateRequest} onClick={createRequest}>{busy ? 'Submitting…' : 'Submit blood request'}</button>
        </section>}

        {tab === 'myRequests' && <section className="panel wide-panel bank-list"><div className="section-head"><div><h2>My blood requests</h2><p>Review donor responses. When a donor accepts, you will also receive an alert.</p></div><button className="secondary" onClick={() => refresh()} disabled={loading}><RefreshCw size={16} /> Refresh</button></div>
          {myRequests.length === 0 ? <div className="empty"><Droplets size={30} /><h3>You have not created a request yet</h3><p>Create a request and matching donors can express interest or decline it.</p><button className="primary" onClick={() => setTab('newRequest')}>Create request</button></div> : myRequests.map(request => <div className="my-request-card" key={request.requestId}>
            <div className="my-request-heading"><div><span className="blood small-blood">{request.bloodGroup}</span><b>{request.unitsRequired} unit{request.unitsRequired === 1 ? '' : 's'} · {request.city}, {request.state}</b></div><span className="status-chip">{request.status}</span></div>
            <p className="muted">{request.urgency || 'STANDARD'} · Created {formatDate(request.createdAt)} · {request.acceptedCount || 0}/{request.unitsRequired} offers accepted</p>
            <div className="response-list"><b>Donor responses</b>
              {(responsesByRequest[request.requestId] || []).length === 0 ? <p className="muted">No donor has responded yet.</p> : (responsesByRequest[request.requestId] || []).map(offer => <div className="response-row" key={offer.responderId}>
                <div><b>{offer.responderName || 'Registered donor'}</b><p className="muted">{offer.bloodGroup} · {offer.status.replace(/_/g, ' ')} · {formatDate(offer.createdAt)}</p></div>
                {offer.status === 'DONOR_ACCEPTED' && (request.status === 'OPEN' || request.status === 'IN_PROGRESS') && <div className="bank-actions"><button className="primary" disabled={busy} onClick={() => decideOffer(request, offer, 'ACCEPT')}>Accept & choose visit</button><button className="secondary danger" disabled={busy} onClick={() => decideOffer(request, offer, 'DECLINE')}>Decline offer</button></div>}
                {offer.status === 'DONOR_ACCEPTED' && request.status !== 'OPEN' && request.status !== 'IN_PROGRESS' && <span className="status-chip">Request no longer accepting offers</span>}
              </div>)}
            </div>
          </div>)}
        </section>}

        {tab === 'profile' && <section className="panel wide-panel form-panel"><div className="section-head"><div><h2>My profile</h2><p>Your details are used for matching and account management. Keep them current.</p></div><UserRound /></div>
          <div className="two"><label>Full name<input value={profileForm.fullName} onChange={event => setProfileField('fullName', event.target.value)} /></label><label>Age<input type="number" min="13" max="120" value={profileForm.age} onChange={event => setProfileField('age', Number(event.target.value))} /></label></div>
          <div className="two"><label>Gender<select value={profileForm.gender} onChange={event => setProfileField('gender', event.target.value)}>{GENDERS.map(g => <option key={g.value} value={g.value}>{g.label}</option>)}</select></label><label>Blood group<select value={profileForm.bloodGroup} onChange={event => setProfileField('bloodGroup', event.target.value)}>{BLOOD_GROUPS.map(g => <option key={g}>{g}</option>)}</select></label></div>
          <label>Phone number<input value={profileForm.phone} onChange={event => setProfileField('phone', event.target.value)} placeholder="+919876543210" /></label>
          <div className="form-divider"><span>Address</span></div><AddressFields value={profileForm.address} onChange={setAddressField} />
          <div className="check-row"><label className="check-label"><input type="checkbox" checked={profileForm.canDonate} onChange={event => setProfileField('canDonate', event.target.checked)} /> I may be available to donate, subject to professional screening.</label><label className="check-label"><input type="checkbox" checked={profileForm.available} onChange={event => setProfileField('available', event.target.checked)} disabled={!profileForm.canDonate} /> Show me in matching results when available.</label><label className="check-label"><input type="checkbox" checked={profileForm.canRequest} onChange={event => setProfileField('canRequest', event.target.checked)} /> I can create blood requests.</label><label className="check-label"><input type="checkbox" checked={profileForm.consentSms} onChange={event => setProfileField('consentSms', event.target.checked)} /> I consent to receive urgent SMS alerts. SMS availability depends on regional configuration.</label></div>
          <button className="primary" disabled={busy} onClick={saveProfile}>{busy ? 'Saving…' : 'Save profile'}</button>
          <p className="small muted">Age, gender, blood group, phone and address are private account information. The donor feed does not reveal your home address or phone number.</p>
        </section>}

        {tab === 'visits' && <section className="panel wide-panel bank-list"><div className="section-head"><div><h2>Appointments & follow-up</h2><p>Appointment requests are confirmed only when a verified technician accepts them.</p></div><button className="secondary" onClick={() => refresh()}><RefreshCw size={16} /> Refresh</button></div>
          {visits.length === 0 ? <div className="empty"><CalendarClock size={30} /><h3>No appointments yet</h3><p>After you accept a donor offer, choose a follow-up option and time slot.</p></div> : visits.map(visit => <div className="bank-row" key={visit.visitId}><div><b>{visitTypeLabel(visit.visitType)}</b><p className="muted">{visit.visitDate} · {visit.visitWindow} · {visit.status.replace(/_/g, ' ')}</p><p className="muted">{addressLabel(visit.address)}</p>{visit.status === 'TECH_DECLINED' && <p className="small muted">The selected provider could not take this appointment. Choose a new visit option or time.</p>}</div><div className="bank-actions"><span className="status-chip">{visit.status.replace(/_/g, ' ')}</span>{visit.status === 'TECH_DECLINED' && <button className="primary" disabled={busy} onClick={() => { setRescheduleVisit(visit); setSelectedOffer(null); setVisitType(visit.visitType); setVisitDate(new Date(Date.now() + 86400000).toISOString().slice(0, 10)); setVisitWindow(visit.visitWindow); }}>Choose another option</button>}</div></div>)}
          <div className="medical-note"><AlertCircle size={16} /><span>Home visits are only for preliminary sample collection or coordination when offered by a licensed provider. Blood donation and transfusion must take place under the supervision of an authorized blood centre or hospital.</span></div>
        </section>}

        {tab === 'alerts' && <section className="panel wide-panel bank-list"><div className="section-head"><div><h2>Alerts</h2><p>When a donor accepts your request, the alert appears here.</p></div><button className="secondary" onClick={() => refresh()}><RefreshCw size={16} /> Refresh</button></div>
          {notifications.length === 0 ? <div className="empty"><Bell size={30} /><h3>No alerts yet</h3><p>Donor responses, appointment updates and matching alerts will appear here.</p></div> : [...notifications].sort((a, b) => b.createdAt.localeCompare(a.createdAt)).map(item => <div className={`alert-row ${item.status === 'UNREAD' ? 'unread' : ''}`} key={item.notificationId}><div className="alert-icon"><Bell size={17} /></div><div className="alert-body"><b>{item.title || 'WinterDrop update'}</b><p>{item.message || `${item.bloodGroup || 'Blood'} · ${item.bankName || ''}`}</p><small>{formatDate(item.createdAt)}</small></div>{item.status === 'UNREAD' && <button className="secondary" onClick={() => markNotificationRead(item.notificationId)}>Mark read</button>}</div>)}
        </section>}

        {tab === 'technician' && isLabTech && <><section className="panel wide-panel bank-list"><div className="section-head"><div><h2>Available appointment requests</h2><p>Home addresses are hidden until you accept an assignment.</p></div><button className="secondary" onClick={() => refresh()}><RefreshCw size={16} /> Refresh</button></div>
          {techQueue.length === 0 ? <div className="empty"><CalendarClock size={30} /><h3>No appointments waiting</h3></div> : techQueue.map(visit => <div className="bank-row" key={visit.visitId}><div><b>{visitTypeLabel(visit.visitType)}</b><p className="muted">{visit.visitDate} · {visit.visitWindow} · Request {visit.requestId.slice(0, 8)}</p></div><div className="bank-actions"><button className="primary" disabled={busy} onClick={() => decideVisit(visit.visitId, 'ACCEPT')}>Accept visit</button><button className="secondary danger" disabled={busy} onClick={() => decideVisit(visit.visitId, 'DECLINE')}>Decline</button></div></div>)}
        </section><section className="panel wide-panel bank-list"><div className="section-head"><div><h2>Assigned to me</h2><p>Full address is shown only after you accept the visit.</p></div></div>{assignedVisits.map(visit => <div className="bank-row" key={visit.visitId}><div><b>{visitTypeLabel(visit.visitType)}</b><p className="muted">{visit.visitDate} · {visit.visitWindow} · {visit.status}</p><p>{visit.requesterName || 'Requester'}</p>{visit.requesterPhone && <p>Contact: {visit.requesterPhone}</p>}<p>{addressLabel(visit.address)}</p></div></div>)}</section></>}

        {tab === 'bank' && <section className="panel wide-panel bank-list"><div className="section-head"><div><h2>Register your blood bank</h2><p>Verified institutions can coordinate through WinterDrop. Normal users can create personal blood requests from the Request blood tab.</p></div><ShieldCheck /></div>
          {activeApplications.map(application => <div className="banner info" key={application.applicationId}><b>{application.bankName}</b> · Application status: {application.status}</div>)}
          {myApplications.length > 0 && <div className="application-history"><h3>Application history</h3>{myApplications.map(application => <div className="bank-row" key={application.applicationId}><div><b>{application.bankName}</b><p className="muted">{application.registrationNumber} · {application.status} · {new Date(application.createdAt).toLocaleDateString()}</p></div></div>)}</div>}
          {!activeApplications.some(item => item.status === 'PENDING' || item.status === 'APPROVED') && <>
            <label>Registered blood bank name<input value={bankName} onChange={event => setBankName(event.target.value)} placeholder="Institution name" /></label>
            <label>Registration / licence number<input value={registrationNumber} onChange={event => setRegistrationNumber(event.target.value)} placeholder="Official registration number" /></label>
            <label>Institution address<textarea value={bankAddress} onChange={event => setBankAddress(event.target.value)} rows={3} placeholder="Complete registered address" /></label>
            <label>Contact phone (international format)<input value={bankPhone} onChange={event => setBankPhone(event.target.value)} placeholder="+919876543210" /></label>
            <label>Registration evidence (PDF, PNG or JPEG; max 5 MB)<input id="bank-document" type="file" accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg" onChange={event => setBankDocument(event.target.files?.[0] || null)} /></label>
            {bankDocument && <p className="small muted">Selected: {bankDocument.name} ({(bankDocument.size / 1024).toFixed(0)} KB)</p>}
            <button className="primary" disabled={busy} onClick={submitBankApplication}>Upload document and submit application</button>
          </>}
        </section>}

        {tab === 'admin' && isAdmin && <section className="panel wide-panel bank-list"><div className="section-head"><div><h2>Blood bank verification</h2><p>Review institutional documents before granting privileged access.</p></div><button className="secondary" onClick={() => refresh()}><RefreshCw size={16} /> Refresh</button></div>
          {pendingApplications.length === 0 ? <div className="empty"><CheckCircle2 size={30} /><h3>No pending applications</h3></div> : pendingApplications.map(application => <div className="admin-application" key={application.applicationId}><div><b>{application.bankName}</b><p className="muted">Registration: {application.registrationNumber}</p><p className="muted">{application.address}</p><p className="muted">Contact: {application.contactPhone}</p><p className="muted">Submitted: {formatDate(application.createdAt)}</p></div><div className="bank-actions"><button className="secondary" onClick={() => openApplicationDocument(application.applicationId)}><FileText size={15} /> View document</button><button className="primary" disabled={busy} onClick={() => reviewApplication(application.applicationId, 'approve')}>Approve</button><button className="secondary danger" disabled={busy} onClick={() => reviewApplication(application.applicationId, 'reject')}>Reject</button></div></div>)}
          <div className="admin-help"><b>Lab technician access</b><p>Only trained personnel from approved providers should be assigned the <code>LAB_TECHS</code> Cognito group by an administrator. Do not grant this group to ordinary accounts.</p></div>
        </section>}
      </main>
      <footer>WinterDrop is a coordination platform, not a medical provider. Donor eligibility, blood compatibility, testing, collection and transfusion are determined by licensed professionals. Home visits, where available, are for preliminary sample collection or coordination—not blood donation.</footer>

      {(selectedOffer || rescheduleVisit) && <div className="modal-backdrop" role="presentation"><section className="modal" role="dialog" aria-modal="true" aria-labelledby="visit-modal-title"><button className="modal-close" onClick={() => { setSelectedOffer(null); setRescheduleVisit(null); }} aria-label="Close"><X size={18} /></button><div className="modal-kicker"><CalendarClock size={18} /> NEXT STEP</div><h2 id="visit-modal-title">{rescheduleVisit ? 'Choose another appointment option' : 'Accept donor offer & choose a follow-up'}</h2><p className="muted">{selectedOffer ? `${selectedOffer.offer.responderName || 'A donor'} accepted your ${selectedOffer.request.bloodGroup} request. Choose how a verified provider should coordinate the next step.` : 'The previous technician could not take this slot. Select another option or time window.'}</p>
        <label>Follow-up option<select value={visitType} onChange={event => setVisitType(event.target.value)}>{VISIT_TYPES.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label>
        <p className="small muted">{VISIT_TYPES.find(option => option.value === visitType)?.detail}</p>
        <div className="two"><label>Preferred date<input type="date" value={visitDate} min={new Date().toISOString().slice(0, 10)} max={new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10)} onChange={event => setVisitDate(event.target.value)} /></label><label>Time window<select value={visitWindow} onChange={event => setVisitWindow(event.target.value)}>{VISIT_WINDOWS.map(window => <option key={window}>{window}</option>)}</select></label></div>
        <div className="medical-note"><AlertCircle size={16} /><span>Home sample collection is not a blood donation. Actual donation and transfusion must be handled by a licensed blood centre or hospital after professional screening.</span></div>
        <div className="modal-actions"><button className="secondary" onClick={() => { setSelectedOffer(null); setRescheduleVisit(null); }}>Cancel</button><button className="primary" disabled={busy} onClick={rescheduleVisit ? rescheduleAppointment : confirmOfferAndVisit}>{busy ? 'Saving…' : rescheduleVisit ? 'Reschedule appointment' : 'Accept offer & request appointment'}</button></div>
      </section></div>}
    </div>
  );
}

function AddressFields({ value, onChange }: { value: Address; onChange: (key: keyof Address, value: string) => void }) {
  return <>
    <label>Address line 1<input value={value.addressLine1} onChange={event => onChange('addressLine1', event.target.value)} placeholder="House / flat, street" /></label>
    <label>Address line 2 (optional)<input value={value.addressLine2} onChange={event => onChange('addressLine2', event.target.value)} placeholder="Apartment, area, locality" /></label>
    <label>Landmark (optional)<input value={value.landmark} onChange={event => onChange('landmark', event.target.value)} placeholder="Nearby landmark" /></label>
    <div className="two"><label>City<input value={value.city} onChange={event => onChange('city', event.target.value)} /></label><label>State<input value={value.state} onChange={event => onChange('state', event.target.value)} /></label></div>
    <div className="two"><label>PIN / postal code<input value={value.postalCode} onChange={event => onChange('postalCode', event.target.value)} /></label><label>Country<input value={value.country} onChange={event => onChange('country', event.target.value)} /></label></div>
  </>;
}
function visitTypeLabel(value: string) {
  return VISIT_TYPES.find(item => item.value === value)?.label || value.replace(/_/g, ' ');
>>>>>>> efcc4ac (debugged)
}
