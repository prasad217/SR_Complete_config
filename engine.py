"""Fixed-origin API client, isolated sessions and reviewed execution."""
from __future__ import annotations
import base64,copy,hashlib,json,mimetypes,re,secrets,ssl,time
from datetime import datetime,timezone
from decimal import Decimal,InvalidOperation,ROUND_HALF_UP
from urllib.parse import quote,urlencode,urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler,HTTPSHandler
from urllib.error import HTTPError,URLError
from catalog import Catalog,Problem,ORIGIN,deref,validate
MAX_FILE=10*1024*1024
MAX_RESPONSE=16*1024*1024
def clone(v):return copy.deepcopy(v)
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()
def redact(v):
    if isinstance(v,list):return [redact(x) for x in v]
    if isinstance(v,dict):return {k:('••••••••' if re.search(r'secret|password|token|credential|api.?key|authentication|headerValue',k,re.I) else redact(x)) for k,x in v.items()}
    return v
def subset(actual,expected):
    if isinstance(expected,dict):return isinstance(actual,dict) and all(k in actual and subset(actual[k],v) for k,v in expected.items())
    if isinstance(expected,list):return isinstance(actual,list) and len(actual)==len(expected) and all(subset(a,e) for a,e in zip(actual,expected))
    return type(actual)==type(expected) and actual==expected or isinstance(actual,(int,float)) and not isinstance(actual,bool) and isinstance(expected,(int,float)) and not isinstance(expected,bool) and actual==expected
def rows(data):
    if isinstance(data,list):return [x for x in data if isinstance(x,dict)]
    if isinstance(data,dict):
        for key in ('content','items','properties','data','results'):
            if isinstance(data.get(key),list):return rows(data[key])
    raise Problem('The API returned an unfamiliar collection. Inspect the raw response before relying on a search result.',502,'UNSUPPORTED_COLLECTION')
def label(row):
    value=row.get('label') or row.get('name') or row.get('title') or row.get('key') or row.get('id') or ''
    if isinstance(value,dict):return str(value.get('en') or next(iter(value.values()),''))
    return str(value)
def normalized(v):return re.sub(r'[^a-z0-9]+',' ',str(v).lower()).strip()
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):return None
class Vendor:
    def __init__(self,auth):
        self.auth=dict(auth);self.token=None;self.expires=0
        try:
            import certifi
            context=ssl.create_default_context(cafile=certifi.where())
        except ImportError:context=ssl.create_default_context()
        self.opener=build_opener(NoRedirect(),HTTPSHandler(context=context))
    def wire(self,method,path,headers=None,body=None):
        parts=urlsplit(path)
        if not isinstance(path,str) or not path.startswith('/') or path.startswith('//') or parts.netloc or parts.scheme or parts.fragment or '..' in parts.path:raise Problem('The request is outside the registered SmartRecruiters API.',403)
        req=Request(ORIGIN+path,method=method,data=body,headers={'Accept':'application/json, text/csv, application/pdf, */*',**(headers or {})})
        try:
            with self.opener.open(req,timeout=130) as r:
                raw=r.read(MAX_RESPONSE+1)
                if len(raw)>MAX_RESPONSE:raise Problem('Response exceeds 16 MB. Narrow the request or report.',502,'RESPONSE_TOO_LARGE')
                typ=r.headers.get('Content-Type','').split(';')[0].lower().strip();fmt='json';data=None
                if raw:
                    if 'json' in typ:
                        try:data=json.loads(raw,parse_constant=lambda _:(_ for _ in ()).throw(ValueError()))
                        except (ValueError,UnicodeDecodeError):raise Problem('The API response was not valid JSON.',502,'UNREADABLE_RESPONSE') from None
                    elif typ.startswith('text/'):
                        try:data=raw.decode('utf-8');fmt='text'
                        except UnicodeDecodeError:data=base64.b64encode(raw).decode();fmt='binary'
                    else:data=base64.b64encode(raw).decode();fmt='binary'
                filename=re.search(r'filename="?([^";]+)',r.headers.get('Content-Disposition',''))
                filename=re.sub(r'[^A-Za-z0-9_.-]','_',filename[1])[:120] if filename else 'api-response'+(mimetypes.guess_extension(typ) or '.json')
                return {'status':r.status,'data':data,'format':fmt,'content_type':typ,'bytes':len(raw),'filename':filename,'request_id':r.headers.get('X-Request-Id')}
        except HTTPError as e:
            messages={400:'The tenant rejected an input value or dependency.',401:'Credentials are invalid or expired. Reconnect.',403:'Access denied. Check scopes, system role, access group and entitlement.',404:'The resource was not found or is outside your access.',409:'The request conflicts with tenant data.',422:'Tenant validation rejected these values.',429:'Rate limited. Wait before retrying; writes are never retried automatically.'}
            raise Problem(messages.get(e.code,'The vendor could not complete this request.'),e.code if 400<=e.code<500 else 502,'VENDOR_'+str(e.code)) from None
        except (URLError,TimeoutError,OSError):raise Problem('API connection failed. If a write was submitted, inspect the tenant before trying again.',502,'NETWORK_ERROR') from None
    def request(self,method,path,headers=None,body=None):
        if self.auth['type']=='api_key':auth={'X-SmartToken':self.auth['secret']}
        else:
            if self.auth['type']=='oauth_client' and time.monotonic()>=self.expires:
                result=self.wire('POST','/identity/oauth/token',{'Content-Type':'application/x-www-form-urlencoded'},urlencode({'grant_type':'client_credentials','client_id':self.auth['client_id'],'client_secret':self.auth['secret']}).encode())['data']
                if not isinstance(result,dict) or not isinstance(result.get('access_token'),str):raise Problem('OAuth did not return an access token.',502)
                self.token=result['access_token']
                try:self.expires=time.monotonic()+max(1,int(result.get('expires_in',1800))-30)
                except (ValueError,TypeError):raise Problem('OAuth returned an invalid expiry.',502) from None
            auth={'Authorization':'Bearer '+(self.token if self.auth['type']=='oauth_client' else self.auth['secret'])}
        return self.wire(method,path,{**(headers or {}),**auth},body)
def patch_json(original,patch):
    out=clone(original)
    def tokens(p):
        if not isinstance(p,str) or p and not p.startswith('/') or re.search(r'~(?![01])',p):raise ValueError()
        return [] if p=='' else [x.replace('~1','/').replace('~0','~') for x in p[1:].split('/')]
    def index(key,length,add=False):
        if add and key=='-':return length
        if not re.fullmatch(r'0|[1-9][0-9]*',key):raise ValueError()
        i=int(key)
        if i>=length+(1 if add else 0):raise IndexError()
        return i
    def get(node,parts):
        for key in parts:node=node[index(key,len(node))] if isinstance(node,list) else node[key]
        return node
    for step in patch:
        try:
            action=step['op'];parts=tokens(step['path'])
            if action not in {'add','replace','remove','copy','move','test'}:raise ValueError()
            if action in {'copy','move'}:
                origin=tokens(step['from']);value=clone(get(out,origin))
                if action=='move':
                    if parts[:len(origin)]==origin and len(parts)>len(origin):raise ValueError()
                    out=patch_json(out,[{'op':'remove','path':step['from']}])
            elif action!='remove':value=clone(step['value'])
            if action=='test':
                if not subset(get(out,parts),value) or not subset(value,get(out,parts)):raise Problem('JSON Patch test failed.',409)
                continue
            if not parts:out=None if action=='remove' else value;continue
            parent=get(out,parts[:-1]);key=parts[-1]
            if isinstance(parent,list):
                i=index(key,len(parent),action in {'add','copy','move'})
                if action=='remove':parent.pop(i)
                elif action=='replace':parent[i]=value
                else:parent.insert(i,value)
            elif isinstance(parent,dict):
                if action in {'remove','replace'} and key not in parent:raise KeyError()
                if action=='remove':del parent[key]
                else:parent[key]=value
            else:raise TypeError()
        except (KeyError,TypeError,IndexError,ValueError):raise Problem('JSON Patch refers to a missing or invalid location.',422) from None
    return out
class Demo:
    def __init__(self):
        self.calls=[];self.records={};self.deleted=set()
        self.records['/configuration/company']={'id':'demo-company','name':'Northstar demo'}
        self.records['/configuration/job-properties']={'content':[{'id':'salary','key':'salary','label':'Salary','category':'job','type':'TEXT','active':True,'visible':True,'required':False},{'id':'department','key':'department','label':'Department','category':'organization','type':'SINGLE_SELECT','active':True,'visible':True,'required':True},{'id':'salary_range','key':'salary_range','label':'Salary range','category':'job','type':'TEXT','active':False,'visible':False,'required':False}]}
        self.records['/configuration/job-properties/salary']=clone(self.records['/configuration/job-properties']['content'][0])
        self.records['/configuration/candidate-properties']=[{'id':k,'key':k,'label':n,'type':'CURRENCY','active':True,'contexts':['PROFILE','OFFER_FORM']} for k,n in [('ctc','Annual CTC'),('basic','Basic salary'),('hra','HRA'),('special','Special allowance')]]
        self.records['/configuration/offer-properties']=clone(self.records['/configuration/candidate-properties'][1:])
        self.records['/jobs/demo-job-001']={'id':'demo-job-001','title':'SuccessFactors Consultant','refNumber':'NS-1042','status':'CREATED','industry':{'id':'computer_software'},'function':{'id':'consulting'},'experienceLevel':{'id':'associate'},'typeOfEmployment':{'id':'permanent'},'location':{'city':'Chennai','countryCode':'in'},'properties':[]}
        self.records['/candidates/demo-candidate-001']={'id':'demo-candidate-001','firstName':'Alex','lastName':'Morgan','email':'alex@example.test'}
        self.records['/candidates/demo-candidate-001/jobs/demo-job-001/properties']=[{'id':k,'value':{'code':'INR','value':v}} for k,v in [('ctc',1200000),('basic',0),('hra',0),('special',0)]]
        for k,values in {'industries':[('computer_software','Computer software'),('financial_services','Financial services')],'functions':[('engineering','Engineering'),('consulting','Consulting')],'levels':[('associate','Associate'),('director','Director')],'typesOfEmployment':[('permanent','Full-time'),('contract','Contract')]}.items():self.records['/v1/'+k]={'content':[{'id':i,'label':l} for i,l in values]}
    def request(self,method,path,headers=None,body=None):
        self.calls.append((method,path));route=urlsplit(path).path;value=json.loads(body) if body and 'json' in (headers or {}).get('Content-Type','') else None;status=200
        if method in {'GET','HEAD'}:
            if route in self.deleted:raise Problem('Demo resource not found.',404,'VENDOR_404')
            if route in self.records:data=clone(self.records[route])
            elif route=='/jobs':data={'content':[clone(self.records['/jobs/demo-job-001'])],'totalFound':1}
            elif route=='/candidates':data={'content':[clone(self.records['/candidates/demo-candidate-001'])],'totalFound':1}
            elif route.endswith('/data'):return {'status':200,'data':'id,status\ndemo-1,READY\n','format':'text','bytes':23,'content_type':'text/csv','filename':'demo-report.csv'}
            elif re.search(r'attachments/[^/]+$|documents/[^/]+$',route):return {'status':200,'data':base64.b64encode(b'Synthetic demo attachment\n').decode(),'format':'binary','bytes':26,'content_type':'application/octet-stream','filename':'demo-attachment.txt'}
            elif 'secret-key' in route:data={'secretKey':'synthetic-secret-do-not-use'}
            else:data={'content':[],'_demo':'No synthetic records for this operation. This is not a tenant response.'}
        elif method=='DELETE':self.deleted.add(route);self.records.pop(route,None);data=None;status=204
        elif method=='POST':
            identifier='demo-'+secrets.token_hex(4);data={**(value if isinstance(value,dict) else {}),'id':identifier};self.records[route+'/'+identifier]=clone(data);status=201
            if route in self.records and isinstance(self.records[route],dict) and isinstance(self.records[route].get('content'),list):self.records[route]['content'].append(clone(data))
        elif method=='PATCH':
            old=clone(self.records.get(route,{}));data=patch_json(old,value) if isinstance(value,list) else {**old,**(value or {})};self.records[route]=clone(data)
            if route.startswith('/configuration/job-properties/'):
                for field in self.records['/configuration/job-properties']['content']:
                    if field['id']==route.rsplit('/',1)[-1]:field.update(data)
        elif route.endswith('/properties') and isinstance(value,list):
            merged={x['id']:x for x in self.records.get(route,[])};merged.update({x['id']:x for x in value});data=list(merged.values());self.records[route]=clone(data)
        else:data=value;self.records[route]=clone(data)
        return {'status':status,'data':data,'format':'json','content_type':'application/json','bytes':len(json.dumps(data)),'filename':'response.json'}
class ReadOnlyTransport:
    """Reject every non-GET request before handing it to the actual transport."""
    def __init__(self,client):self.client=client
    def request(self,method,path,headers=None,body=None):
        if method!='GET' or body is not None:raise Problem('This server is locked to read-only GET requests.',403,'READ_ONLY')
        return self.client.request(method,path,headers,body)
class Workspace:
    def __init__(self,catalog,preview=False,read_only=False,*,review_live_writes=False):
        self.catalog=catalog;self.preview=preview;self.read_only=read_only;self.mode='demo';self.client=ReadOnlyTransport(Demo()) if read_only else Demo();self.company={'id':'demo-company','name':'Northstar demo'};self.verified=True;self.writes=False
        self.review_live_writes=review_live_writes
        self.csrf=secrets.token_urlsafe(32);self.generation=0;self.last_seen=time.monotonic();self.plans={};self.receipts={};self.activity=[];self.chat=[];self.context={};self.model='';self.salary_settings=None
    def log(self,operation,outcome,path=''):
        self.activity.insert(0,{'time':datetime.now(timezone.utc).isoformat(timespec='seconds'),'operation':operation,'outcome':outcome,'path':path,'mode':self.mode});self.activity[:]=self.activity[:200]
    def status(self):return {'mode':self.mode,'company':self.company,'verified':self.verified,'writes':self.writes,'read_only':self.read_only,'review_live_writes':self.review_live_writes,'csrf':self.csrf,'preview':self.preview,'summary':self.catalog.summary(),'activity':self.activity,'model':self.model,'session_minutes':60}
    def connect(self,data,factory=Vendor):
        if data.get('mode')=='demo':client=Demo();company={'id':'demo-company','name':'Northstar demo'};mode='demo';verified=True
        else:
            if self.preview:raise Problem('This preview uses demo data. Run the local package to connect your instance.',403)
            typ=data.get('auth_type');secret=data.get('secret')
            if self.read_only and typ=='oauth_client':raise Problem('Read-only mode requires an existing API key or access token; OAuth token creation is disabled.',403,'READ_ONLY')
            if typ not in {'api_key','bearer','oauth_client'} or not isinstance(secret,str) or not secret.strip() or len(secret)>8192 or any(ord(c)<32 or ord(c)==127 for c in secret):raise Problem('Choose authentication and enter a valid API credential.')
            auth={'type':typ,'secret':secret.strip()}
            if typ=='oauth_client':
                if not isinstance(data.get('client_id'),str) or not data['client_id'].strip():raise Problem('Enter the OAuth client ID.')
                auth['client_id']=data['client_id'].strip()
            client=factory(auth);client=ReadOnlyTransport(client) if self.read_only else client;company={};success=False;verified=False;last=None
            for key,path in [('company','/configuration/company'),('jobs','/jobs?limit=1')]:
                try:
                    result=client.request('GET',path);success=True
                    if key=='company' and isinstance(result['data'],dict):company={'id':result['data'].get('id') or result['data'].get('identifier'),'name':result['data'].get('name') or 'Connected company'};verified=bool(company['id'])
                except Problem as e:last=e
            if not success:raise last or Problem('No API read could be verified.',403)
            expected=str(data.get('expected_company_id') or '').strip()
            if expected and expected!=company.get('id'):raise Problem('Company ID mismatch. The new connection was not installed.',409,'TENANT_MISMATCH')
            mode='live'
        self.client=ReadOnlyTransport(client) if self.read_only and not isinstance(client,ReadOnlyTransport) else client;self.company=company;self.verified=verified;self.mode=mode;self.writes=False;self.generation+=1;self.plans.clear();self.receipts.clear();self.chat.clear();self.context.clear();self.salary_settings=None
        self.log('Connection','Demo ready' if mode=='demo' else 'Read access checked');return self.status()
    def set_writes(self,value):
        if not isinstance(value,bool):raise Problem('The change setting must be true or false.')
        if value and self.read_only:raise Problem('Read-only lock: changes cannot be enabled in this server.',403,'READ_ONLY')
        if value and self.review_live_writes and self.mode!='live':
            raise Problem('Connect your SmartRecruiters instance before enabling live changes.',403,'LIVE_CONNECTION_REQUIRED')
        if value and self.mode=='live' and not self.verified:raise Problem('Company identity must be verified before live changes are enabled. Grant company_read and reconnect.',403)
        self.writes=value;return self.status()
    def build(self,data):
        allowed={'operation_id','path_params','query','headers','body','files','content_type','allow_sensitive'}
        if not isinstance(data,dict) or set(data)-allowed:raise Problem('Only the selected operation and its declared inputs are accepted.',422)
        op=self.catalog.get(data.get('operation_id'))
        if self.read_only and op['write']:raise Problem('Read-only lock: create, update, delete and send actions are blocked.',403,'READ_ONLY')
        if not op['executable']:raise Problem(' '.join(op['blocked']),403,'REFERENCE_ONLY')
        spec=self.catalog.specs[op['family']];groups={k:data.get(k,{}) for k in ['path_params','query','headers']};declared={k:set() for k in groups};path=op['path'];query=[];headers={}
        if any(not isinstance(x,dict) for x in groups.values()):raise Problem('Request parameters must be JSON objects.')
        scalar=lambda v:'true' if v is True else 'false' if v is False else str(v)
        for p in op['params']:
            group={'path':'path_params','query':'query','header':'headers'}.get(p.get('in'))
            if not group:continue
            key=p['name'];declared[group].add(key);value=groups[group].get(key)
            if value is None or value=='':
                if p.get('required'):raise Problem('Enter '+key+'.',422,'MISSING_PARAMETER',[{'field':group+'.'+key,'message':'Required'}])
                continue
            validate(value,p.get('schema',{'type':p.get('type','string')}),spec,group+'.'+key)
            if group=='path_params':
                value=scalar(value)
                if any(x in value for x in ['/','\\','..','%','\r','\n']):raise Problem('Record identifiers cannot contain path fragments.')
                path=path.replace('{'+key+'}',quote(value,safe=''))
            elif group=='headers':
                if key.lower() in {'authorization','cookie','host','x-smarttoken','content-type','content-length'} or '\r' in str(value) or '\n' in str(value):raise Problem('Authentication and transport headers cannot be overridden.')
                headers[key]=scalar(value)
            elif isinstance(value,list):
                style=p.get('style','form');explode=p.get('explode',style=='form')
                if style=='form' and explode:query.extend((key,scalar(v)) for v in value)
                else:query.append((key,{'spaceDelimited':' ','pipeDelimited':'|'}.get(style,',').join(scalar(v) for v in value)))
            elif isinstance(value,dict):
                if p.get('style')=='deepObject':query.extend((key+'['+str(k)+']',scalar(v)) for k,v in value.items())
                elif p.get('style','form')=='form':
                    if p.get('explode',True):query.extend((str(k),scalar(v)) for k,v in value.items())
                    else:query.append((key,','.join(x for k,v in value.items() for x in [str(k),scalar(v)])))
                else:raise Problem('Unsupported object parameter encoding.',422)
            else:query.append((key,scalar(value)))
        for group,values in groups.items():
            if set(values)-declared[group]:raise Problem('Unknown '+group+' parameter: '+', '.join(set(values)-declared[group]),422)
        if '{' in path:raise Problem('Complete the target identifiers.',422)
        if query:path+='?'+urlencode(query)
        media=data.get('content_type') or (op['media'][0] if op['media'] else None)
        if media and media not in op['media']:raise Problem('Use a request format published for this operation.',422)
        value=clone(data.get('body'));files=data.get('files') or {};wire=None;file_meta=[]
        if not isinstance(files,dict):raise Problem('Upload files must be named parts.')
        if op['body_required'] and value is None and not files:raise Problem('Complete the request body.',422,'MISSING_BODY')
        if media:
            schema=op['content'][media].get('schema',{})
            if media=='multipart/form-data':
                value={} if value is None else value
                if not isinstance(value,dict):raise Problem('Multipart fields must be an object.')
                props=deref(schema,spec).get('properties',{});boundary='sr-'+secrets.token_hex(20);parts=[]
                if any(deref(p,spec).get('format')=='binary' for p in props.values()) and not files:raise Problem('Select the upload file.',422,'MISSING_FILE')
                for name,upload in files.items():
                    if name not in props or deref(props[name],spec).get('format')!='binary':raise Problem('This file part is not declared by the API.',422)
                    try:raw=base64.b64decode(upload['data'],validate=True)
                    except (KeyError,ValueError,TypeError):raise Problem('The file could not be decoded.') from None
                    if len(raw)>MAX_FILE:raise Problem('Each file must be 10 MB or smaller.',413)
                    filename=re.sub(r'[^A-Za-z0-9_.-]','_',str(upload.get('name') or 'upload.bin'))[:120];typ=str(upload.get('type') or 'application/octet-stream')
                    if not re.fullmatch(r'[A-Za-z0-9.+_-]+/[A-Za-z0-9.+_-]+',typ):raise Problem('Invalid file content type.')
                    value[name]=filename;file_meta.append({'field':name,'name':filename,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
                    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\nContent-Type: {typ}\r\n\r\n'.encode()+raw+b'\r\n')
                validate(value,schema,spec)
                for name,v in value.items():
                    if name not in files:parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{json.dumps(v) if isinstance(v,(dict,list)) else scalar(v)}\r\n'.encode())
                wire=b''.join(parts)+f'--{boundary}--\r\n'.encode();headers['Content-Type']=media+'; boundary='+boundary
            elif media in {'application/octet-stream','application/pdf'}:
                try:upload=files['file'];wire=base64.b64decode(upload['data'],validate=True)
                except (KeyError,ValueError,TypeError):raise Problem('Select a valid file.') from None
                if len(wire)>MAX_FILE:raise Problem('File exceeds 10 MB.',413)
                file_meta=[{'name':str(upload.get('name','upload.bin')),'bytes':len(wire),'sha256':hashlib.sha256(wire).hexdigest()}];headers['Content-Type']=media
            elif value is not None:
                validate(value,schema,spec)
                wire=urlencode(value,doseq=True).encode() if media=='application/x-www-form-urlencoded' else str(value).encode() if media=='text/plain' else json.dumps(value,allow_nan=False,ensure_ascii=False).encode();headers['Content-Type']=media
        elif value is not None or files:raise Problem('This operation does not accept a body.',422)
        if wire and len(wire)>18*1024*1024:raise Problem('The total request exceeds 18 MB.',413)
        return {'op':op,'path':path,'headers':headers,'wire':wire,'value':value,'files':file_meta,'content_type':media}
    def receipt(self,result,op):
        rid=secrets.token_urlsafe(18);self.receipts[rid]={**clone(result),'mode':self.mode,'operation':self.catalog.public(op)}
        while len(self.receipts)>20 or len(self.receipts)>1 and sum(x.get('bytes',0) for x in self.receipts.values())>32*1024*1024:self.receipts.pop(next(iter(self.receipts)))
        return {**result,'receipt_id':rid,'mode':self.mode,'operation':self.catalog.public(op)}
    def read(self,data):
        req=self.build(data);op=req['op']
        if op['write']:raise Problem('Use a reviewed change preview for this action.',403)
        if op['sensitive'] and data.get('allow_sensitive') is not True:raise Problem('This read exposes a credential. Acknowledge sensitive output in the action form first.',403,'SENSITIVE_READ')
        result=self.client.request(op['method'],req['path'],req['headers'],req['wire'])
        if result['format']=='json' and not data.get('allow_sensitive'):result['data']=redact(result['data'])
        self.log(op['title'],'Demo read' if self.mode=='demo' else 'Read · HTTP '+str(result['status']),req['path']);return self.receipt(result,op)
    def lookup_op(self,method,path):return next((o for o in self.catalog.operations.values() if o['method']==method and o['path']==path and o['executable']),None)
    def prepare(self,data):
        req=self.build(data);op=req['op']
        if not op['write']:raise Problem('This is a read action. Run it directly.')
        get=self.lookup_op('GET',op['path']);baseline=None;read_path=urlsplit(req['path']).path
        if get and '{' in op['path'] and not get['sensitive'] and not any(p.get('required') and p['in']!='path' for p in get['params']):
            try:
                before=self.client.request('GET',read_path)
                if before['format']=='json':baseline=before['data']
            except Problem as e:
                if e.code!='VENDOR_404':raise
        else:get=None
        now=time.monotonic();self.plans={k:v for k,v in self.plans.items() if v['expires']>now}
        if len(self.plans)>=30:raise Problem('Too many pending previews; cancel or wait for them to expire.',429)
        identifier=secrets.token_urlsafe(24);word='DELETE' if op['method']=='DELETE' else 'APPLY'
        public={'id':identifier,'operation':self.catalog.public(op),'path':req['path'],'method':op['method'],'headers':redact(req['headers']),'body':redact(req['value']),'before':redact(baseline),'files':req['files'],'content_type':req['content_type'],'company':self.company,'mode':self.mode,'confirmation':word,'expires_minutes':10}
        self.plans[identifier]={'public':public,'request':req,'baseline':baseline,'read_path':read_path,'read_op':get,'expires':now+600,'state':'pending','generation':self.generation}
        self.log(op['title'],'Preview ready',req['path']);return public
    def plan(self,identifier):
        if not isinstance(identifier,str) or identifier not in self.plans:raise Problem('This preview is not in the current session.',404,'STALE_PLAN')
        p=self.plans[identifier]
        if p['state']!='pending' or p['expires']<=time.monotonic() or p['generation']!=self.generation:raise Problem('This preview expired, was cancelled or was already submitted.',409,'STALE_PLAN')
        return p
    def apply(self,data):
        if self.read_only:raise Problem('Read-only lock: no change can be submitted.',403,'READ_ONLY')
        p=self.plan(data.get('plan_id'));public=p['public'];req=p['request'];op=req['op']
        if data.get('confirmed') is not True or data.get('confirmation')!=public['confirmation']:raise Problem('Review this request and enter the confirmation word.',403,'CONFIRMATION_REQUIRED')
        if self.mode=='live' and (not self.writes or not self.verified):raise Problem('Enable live changes for the verified company in Connection first.',403,'WRITES_DISABLED')
        if p['baseline'] is not None:
            fresh=self.client.request('GET',p['read_path'])
            if fresh['format']!='json' or digest(fresh['data'])!=digest(p['baseline']):p['state']='conflict';raise Problem('The record changed after preview. Reload and prepare again.',409,'CONCURRENT_CHANGE')
        p['state']='submitted'
        if self.context.get('confirm_plan')==public['id']:self.context.clear()
        try:result=self.client.request(op['method'],req['path'],req['headers'],req['wire'])
        except Problem:self.log(op['title'],'Submission unverified; inspect tenant',req['path']);raise
        verified=False;message='The API accepted the request; final state has not been independently verified.'
        if result['status']==202:message='Accepted for asynchronous processing. Check its status before treating it as complete.'
        else:
            read_path=p['read_path'] if p['read_op'] else None
            if op['method']=='POST' and isinstance(result.get('data'),dict) and result['data'].get('id'):
                candidate=op['path'].rstrip('/')+'/{createdId}'
                match=next((r for r in self.catalog.operations.values() if r['method']=='GET' and r['executable'] and not r['sensitive'] and re.sub(r'\{[^}]+\}','{}',r['path'])==re.sub(r'\{[^}]+\}','{}',candidate)),None)
                identifier=str(result['data']['id'])
                if match and re.fullmatch(r'[A-Za-z0-9_-]+',identifier):read_path=urlsplit(req['path']).path.rstrip('/')+'/'+identifier
            if read_path:
                try:
                    after=self.client.request('GET',read_path)
                    expected=req['value']
                    if op['method']=='PATCH' and isinstance(expected,list) and p['baseline'] is not None:expected=patch_json(p['baseline'],expected)
                    if op['method']!='DELETE' and after['format']=='json':
                        if op['schema_path'].endswith('/properties') and isinstance(expected,list) and isinstance(after['data'],list):
                            by_id={str(v.get('id')):v for v in after['data'] if isinstance(v,dict)};verified=all(isinstance(v,dict) and str(v.get('id')) in by_id and subset(by_id[str(v['id'])],v) for v in expected)
                        elif expected is not None:verified=subset(after['data'],expected)
                        message='Requested values matched a fresh API read.' if verified else 'A fresh read succeeded, but the requested values could not be fully matched. Inspect the tenant.'
                except Problem as e:
                    if op['method']=='DELETE' and e.code=='VENDOR_404':verified=True;message='A fresh read returned 404 for the removed resource.'
                    else:message='The API accepted the request, but the follow-up read was unavailable.'
        p['state']='verified' if verified else 'acknowledged';self.log(op['title'],('Demo · ' if self.mode=='demo' else '')+('Verified' if verified else 'API acknowledged'),req['path'])
        if result['format']=='json':result['data']=redact(result['data'])
        return {**self.receipt(result,op),'verified':verified,'verification':message,'no_automatic_retry':True}
    def field_search(self,kind,query='',exact=False):
        paths={'job':'/configuration/job-properties','application':'/configuration/candidate-properties','offer':'/configuration/offer-properties'}
        if kind not in paths:raise Problem('Choose job, application or offer fields.')
        op=self.lookup_op('GET',paths[kind])
        if not op:raise Problem('The field-discovery operation is missing from the catalog.',500)
        result=self.read({'operation_id':op['id']});collection=rows(result['data']);needle=normalized(query)
        matches=[];related=[]
        for field in collection:
            values=[label(field),str(field.get('key','')),str(field.get('id',''))];is_exact=bool(needle) and any(normalized(v)==needle for v in values)
            if not needle or is_exact:matches.append(field)
            elif any(needle in normalized(v) for v in values):related.append(field)
        data=result['data'];more=isinstance(data,dict) and bool(data.get('nextPageId') or data.get('nextPage') or data.get('next') or data.get('totalFound',len(collection))>len(collection))
        result.update(matches=matches if exact else matches+related,exact_matches=matches if needle else [],related_matches=related,query=query,field_kind=kind,scanned=len(collection),complete=not more,source_path=paths[kind]);return result
    def job_lookups(self):return {key:rows(self.client.request('GET',path)['data']) for key,path in {'industry':'/v1/industries','function':'/v1/functions','experienceLevel':'/v1/levels','typeOfEmployment':'/v1/typesOfEmployment'}.items()}
    def enrich(self,data):
        job=str(data.get('job_id',''));fields=data.get('fields')
        if not re.fullmatch(r'[A-Za-z0-9_-]+',job):raise Problem('Enter the job ID.')
        if not isinstance(fields,dict) or not fields or set(fields)-{'industry','function','experienceLevel','typeOfEmployment','location'}:raise Problem('Choose at least one of the five standard fields.')
        current=self.client.request('GET','/jobs/'+job)['data'];lookups=self.job_lookups() if any(k!='location' for k in fields) else {};patch=[]
        for key,value in fields.items():
            if key=='location':
                if not isinstance(value,dict):raise Problem('Location must be an object.')
                if value.get('identifier'):desired={'identifier':str(value['identifier'])}
                else:
                    if not isinstance(value.get('city'),str) or not value['city'].strip() or not re.fullmatch(r'[A-Za-z]{2}',str(value.get('countryCode',''))):raise Problem('Location needs city and two-letter country code, or a predefined identifier.')
                    desired={'city':value['city'].strip(),'countryCode':value['countryCode'].lower()}
                    if value.get('regionCode'):desired['regionCode']=value['regionCode']
            else:
                if str(value) not in {str(v['id']) for v in lookups[key]}:raise Problem('Choose a value returned by the current standard lookup.',422)
                desired={'id':value}
            if not isinstance(current,dict) or not subset(current.get(key),desired):patch.append({'op':'add','path':'/'+key,'value':desired})
        if not patch:raise Problem('Those values already match. No change is needed.',409,'NO_CHANGES')
        op=self.lookup_op('PATCH','/jobs/{jobId}')
        return self.prepare({'operation_id':op['id'],'path_params':{'jobId':job},'body':patch,'content_type':'application/json-patch+json'})
    def salary(self,data):
        candidate=str(data.get('candidate_id',''));job=str(data.get('job_id',''));mapping=data.get('mapping')
        if not all(re.fullmatch(r'[A-Za-z0-9_-]+',v) for v in [candidate,job]):raise Problem('Enter candidate ID and job ID.')
        if not isinstance(mapping,dict) or set(mapping)!={'ctc','basic','hra','special'} or not all(isinstance(x,str) and x for x in mapping.values()) or len(set(mapping.values()))!=4:raise Problem('Map CTC and the three outputs to four separate fields.')
        defs={str(v['id']):v for v in rows(self.client.request('GET','/configuration/candidate-properties')['data'])}
        types={k:str(v.get('type','')).upper() for k,v in defs.items()}
        if any(x not in defs or types[x] not in {'NUMBER','CURRENCY'} or defs[x].get('active') is False for x in mapping.values()):raise Problem('Select existing active NUMBER or CURRENCY application fields.')
        raw=self.client.request('GET',f'/candidates/{candidate}/jobs/{job}/properties')['data']
        values={str(x['id']):x.get('value') for x in raw} if isinstance(raw,list) else {str(k):v.get('value') if isinstance(v,dict) and 'value' in v and 'code' not in v else v for k,v in raw.items()} if isinstance(raw,dict) else {}
        ctc=values.get(mapping['ctc']);currency=data.get('currency')
        if isinstance(ctc,dict):currency=ctc.get('code');ctc=ctc.get('value')
        if not isinstance(currency,str) or not re.fullmatch('[A-Za-z]{3}',currency):raise Problem('Enter the currency for a numeric CTC.')
        if any(isinstance(x,bool) for x in [ctc,data.get('basic_percent'),data.get('hra_percent')]):raise Problem('CTC and percentages must be numbers.')
        try:total=Decimal(str(ctc));b=Decimal(str(data.get('basic_percent')));h=Decimal(str(data.get('hra_percent')))
        except (InvalidOperation,ValueError):raise Problem('Enter valid CTC and percentages.') from None
        if not all(x.is_finite() for x in [total,b,h]) or not 0<total<=Decimal('1000000000000') or not 0<=b<=100 or not 0<=h<=100:raise Problem('CTC must be positive; percentages must be between 0 and 100.')
        if total!=total.quantize(Decimal('.01')):raise Problem('CTC needs at most two decimals.')
        if data.get('period') not in {'ANNUAL','MONTHLY'}:raise Problem('Confirm whether all amounts are annual or monthly.')
        basic=(total*b/100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP);hra=(basic*h/100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP);special=total-basic-hra
        if special<0:raise Problem('Basic and HRA exceed CTC.')
        amounts={'ctc':str(total),'basic':str(basic),'hra':str(hra),'special':str(special)};body=[]
        for k in ['basic','hra','special']:
            val=float(Decimal(amounts[k]));body.append({'id':mapping[k],'value':{'code':currency.upper(),'value':val} if types[mapping[k]]=='CURRENCY' else val})
        op=self.lookup_op('PUT','/candidates/{id}/jobs/{jobId}/properties');plan=self.prepare({'operation_id':op['id'],'path_params':{'id':candidate,'jobId':job},'body':body})
        plan.update(amounts=amounts,currency=currency.upper(),period=data['period']);return plan
