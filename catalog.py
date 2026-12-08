"""Catalog derived from bundled official SmartRecruiters OpenAPI specifications."""
from __future__ import annotations
import copy,hashlib,json,re
from datetime import datetime,date
from pathlib import Path
from urllib.parse import urlsplit
from jsonschema import Draft4Validator,Draft202012Validator,FormatChecker
ROOT=Path(__file__).resolve().parent
ORIGIN='https://api.smartrecruiters.com'
METHODS={'get','post','put','patch','delete','head','options','trace'}
PARTNERS={'feed','assessment_partner','assessment_partner_application','apps_integrations','partners_public_deprecated'}
FORMATS=FormatChecker()
@FORMATS.checks('date-time',raises=(ValueError,TypeError))
def datetime_format(value):
    if not isinstance(value,str):return True
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})',value):return False
    datetime.fromisoformat(value.upper().replace('Z','+00:00'));return True
@FORMATS.checks('date',raises=(ValueError,TypeError))
def date_format(value):
    if not isinstance(value,str):return True
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):return False
    date.fromisoformat(value);return True
class Problem(Exception):
    def __init__(self,message,status=400,code='INVALID_REQUEST',details=None):
        super().__init__(message);self.message=message;self.status=status;self.code=code;self.details=details
def deref(node,spec):
    seen=set()
    while isinstance(node,dict) and '$ref' in node:
        ref=node['$ref']
        if not isinstance(ref,str) or not ref.startswith('#/') or ref in seen:raise Problem('The contract has an unsupported reference.',422,'SCHEMA_REFERENCE')
        seen.add(ref);target=spec
        try:
            for key in ref[2:].split('/'):target=target[key.replace('~1','/').replace('~0','~')]
        except (KeyError,TypeError):raise Problem('An official schema reference is unresolved.',422,'SCHEMA_REFERENCE') from None
        node={**target,**{k:v for k,v in node.items() if k!='$ref'}}
    return node
def request_schema(node):
    if isinstance(node,list):return [request_schema(x) for x in node]
    if not isinstance(node,dict):return node
    out={k:request_schema(v) for k,v in node.items() if k not in {'nullable','example','examples','discriminator','xml'}}
    if isinstance(out.get('required'),list):out['required']=[k for k in out['required'] if not node.get('properties',{}).get(k,{}).get('readOnly')]
    return {'anyOf':[out,{'type':'null'}]} if node.get('nullable') else out
def validate(value,schema,spec,name='body'):
    cls=Draft202012Validator if str(spec.get('openapi','')).startswith('3.1') else Draft4Validator
    if not isinstance(schema,(dict,bool)):raise Problem('This input has no supported request schema.',422,'SCHEMA_UNAVAILABLE')
    prepared={**request_schema(schema),'components':request_schema(spec.get('components',{})),'definitions':request_schema(spec.get('definitions',{}))} if isinstance(schema,dict) else schema
    try:errors=sorted(cls(prepared,format_checker=FORMATS).iter_errors(value),key=lambda e:str(e.path))
    except Exception:raise Problem('The published schema could not be validated; the request was blocked.',422,'SCHEMA_UNSUPPORTED') from None
    if errors:raise Problem('Check the highlighted API inputs.',422,'SCHEMA_VALIDATION',[{'field':name+('.'+'.'.join(map(str,e.path)) if e.path else ''),'message':e.message[:300]} for e in errors[:12]])
def compact(schema,spec,depth=0,seen=None):
    if not isinstance(schema,dict):return schema
    seen=set(seen or [])
    if depth>7:return {'type':'object','description':'Use JSON for this nested value; the server validates the full schema.'}
    if '$ref' in schema:
        if schema['$ref'] in seen:return {'type':'object','description':'Recursive value: use JSON.'}
        seen.add(schema['$ref']);schema=deref(schema,spec)
    keys={'type','format','enum','required','description','default','minimum','maximum','minLength','maxLength','minItems','maxItems','nullable','readOnly','additionalProperties','example'}
    out={k:copy.deepcopy(v) for k,v in schema.items() if k in keys and not (k=='additionalProperties' and isinstance(v,dict))}
    for key in ('properties','items','allOf','oneOf','anyOf'):
        if key not in schema:continue
        if key=='properties':out[key]={k:compact(v,spec,depth+1,seen) for k,v in schema[key].items()}
        elif isinstance(schema[key],list):out[key]=[compact(v,spec,depth+1,seen) for v in schema[key]]
        else:out[key]=compact(schema[key],spec,depth+1,seen)
    return out
FEATURE_NAMES={
'job_fields':('Job fields','Find, create and maintain job-field definitions and choices.','fields'),
'application_fields':('Application fields','Read candidate-field definitions and maintain available choices.','fields'),
'offer_fields':('Offer fields','Read the offer-field definitions exposed by the API.','fields'),
'departments':('Departments','Read and create company departments.','building'),
'locations':('Locations','Manage predefined job locations.','pin'),
'hiring_processes':('Hiring processes','Read hiring processes and their steps.','flow'),
'access_groups':('Access groups','Manage configured groups and their criteria.','shield'),
'sources':('Candidate sources','Read sources and resolve recruiter sources.','link'),
'career_sites':('Career sites','Read career-site configuration.','globe'),
'job_ad_fields':('Job-ad fields','Read and update job-ad field configuration.','fields'),
'custom_scopes':('Country data scopes','Manage custom country data scopes.','globe'),
'company':('Company settings','Read company information and supported configuration.','building'),
'jobs':('Jobs','Search, create and update jobs, positions and job ads.','briefcase'),
'candidates':('Candidate details','Find, create and update candidate profiles.','people'),
'candidate_files':('Candidate files','Read, upload and remove candidate attachments.','document'),
'candidate_tags':('Candidate tags','Read and maintain candidate tags.','list'),
'candidate_consents':('Candidate consent','Read consent decisions and send supported requests.','shield'),
'application_values':('Application field values','Read and update values on a candidate’s application.','fields'),
'application_status':('Application status','Read status history and update supported application status.','activity'),
'candidate_applications':('Candidate applications','Create and read candidate applications on jobs.','document'),
'screening_answers':('Screening answers','Read submitted screening-question answers.','check'),
'resume_parsing':('Resume parsing','Parse resumes and create supported candidate records.','document'),
'onboarding_status':('Onboarding status','Read and set candidate onboarding status.','activity'),
'positions':('Job positions','Create and maintain positions on a job.','briefcase'),
'job_ads':('Job ads','Read, create, update and publish job ads.','document'),
'job_publishing':('Job publishing','Publish, unpublish and schedule unpublishing.','globe'),
'hiring_teams':('Hiring teams','Read and maintain job hiring-team members.','people'),
'job_notes':('Job notes','Read and update job notes.','document'),
'job_status':('Job status','Read status history and update job status.','activity'),
'job_headcount':('Job headcount','Update supported job headcount.','people'),
'job_approvals':('Job approval status','Read the latest job approval request.','check'),
'users':('Users','Users, roles, activation and group membership.','people'),
'approvals':('Approvals','Requests, comments and supported approval decisions.','check'),
'offers':('Offers','Read offers, approval information and offer documents.','document'),
'audit':('Audit events','Read authorized company audit events.','activity'),
'reviews':('Reviews','Review feedback and job scorecard criteria.','star'),
'interviews':('Interviews','Create and maintain interviews, slots and attendance.','calendar'),
'interview_templates':('Interview templates','Templates, preferences and interviewer pools.','calendar'),
'self_scheduling':('Self-scheduling','Candidate scheduling, slots and rescheduling.','calendar'),
'event_management':('Recruiting events','Events, sessions, interviewers and applicants.','calendar'),
'messages':('Messages','Read messages and prepare supported sharing.','chat'),
'message_templates':('Message templates','Manage reusable message templates.','chat'),
'notifications':('Notifications','Supported notification types and preferences.','bell'),
'smartonboard':('Onboarding','Read hires, processes, assignments and submitted forms.','people'),
'reporting':('Reports','Generate reports, inspect status and download files.','chart'),
'webhooks':('Webhooks','Subscriptions, activation, secrets and delivery logs.','plug'),
'posting':('Public job postings','Published jobs and public company information.','globe'),
'apply':('Applications','Application configuration, submission and status.','document'),
'job_applications':('Job applications','Read applications, consents and supported actions.','document'),
'candidate_status':('Candidate-facing status','Read a candidate-facing application status.','activity'),
'assessments':('Assessments','Read assessment orders for an application.','check'),
'url_shortener':('Short URLs','Create a supported SmartRecruiters short link.','link'),
'common_elements':('Standard job choices','Industry, function, experience and employment types.','list')}
def feature_for(family,path):
    if family=='jobs':
        for fragment,feature in [('/positions','positions'),('/jobads','job_ads'),('/publication','job_publishing'),('/unpublishOn','job_publishing'),('/hiring-team','hiring_teams'),('/note','job_notes'),('/approvals','job_approvals'),('/status','job_status'),('/headcount','job_headcount')]:
            if fragment in path:return feature
    if family=='candidates':
        for fragment,feature in [('/attachments','candidate_files'),('/tags','candidate_tags'),('/consent','candidate_consents'),('/screening-answers','screening_answers'),('/onboardingStatus','onboarding_status'),('/properties','application_values'),('/status','application_status'),('/cv','resume_parsing')]:
            if fragment in path:return feature
        if '/jobs/' in path or path.startswith('/jobs/'):return 'candidate_applications'
    if family!='configuration':return family
    mappings=[('/configuration/job-properties','job_fields'),('/configuration/candidate-properties','application_fields'),('/configuration/offer-properties','offer_fields'),('/configuration/departments','departments'),('/configuration/predefined-locations','locations'),('/configuration/hiring-processes','hiring_processes'),('/configuration/access-groups','access_groups'),('/configuration/sources','sources'),('/configuration/career-sites','career_sites'),('/configuration/job-ad-fields','job_ad_fields'),('/configuration/countries','custom_scopes')]
    return next((f for prefix,f in mappings if path.startswith(prefix)),'company')
class Catalog:
    def __init__(self,directory=None):
        self.specs={};self.operations={};self.features={};self.sources={};self.spec_files={};self.hashes={}
        for p in ROOT.glob('contract_sources_*.json'):
            raw=json.loads(p.read_text());rows=raw.get('sources',raw.get('contracts',[])) if isinstance(raw,dict) else raw
            for row in rows:
                key=row.get('id') or row.get('slug') or row.get('family_id') or row.get('family')
                if key:self.sources[key]={**row,'manifest_verified_at':raw.get('verified_at') if isinstance(raw,dict) else None}
        for file in sorted(Path(directory or ROOT/'contracts').glob('*.json')):
            content_bytes=file.read_bytes();spec=json.loads(content_bytes);family=file.stem.replace('.openapi','')
            if not isinstance(spec.get('paths'),dict):continue
            self.specs[family]=spec
            self.spec_files[family]=file.name
            self.hashes[file.name]=hashlib.sha256(content_bytes).hexdigest()
            for path,item in spec['paths'].items():
                for method,op in item.items():
                    if method not in METHODS:continue
                    servers=op.get('servers') or item.get('servers') or spec.get('servers') or [{'url':ORIGIN+spec.get('basePath','')}];server=urlsplit(servers[0].get('url',''))
                    safe=server.scheme=='https' and server.netloc=='api.smartrecruiters.com' and not server.query and not server.fragment and '{' not in server.path
                    full_path=server.path.rstrip('/')+path
                    params={}
                    for p in item.get('parameters',[])+op.get('parameters',[]):
                        p=deref(p,spec);params[(p.get('in'),p.get('name'))]=p
                    body=deref(op.get('requestBody',{}),spec);content=body.get('content',{});media=list(content)
                    supported=[m for m in media if m=='application/json' or m.endswith('+json') or m in {'multipart/form-data','application/x-www-form-urlencoded','application/octet-stream','application/pdf','text/plain'}]
                    blocked=[];deprecated=bool(op.get('deprecated') or family.endswith('_deprecated'))
                    if family in PARTNERS:blocked.append('Partner integration contract: separate partner onboarding or a callback service is required.')
                    if not safe:blocked.append('This contract targets a partner-hosted server.')
                    if deprecated:blocked.append('Deprecated API; shown for reference only.')
                    if media and not supported:blocked.append('The published request format needs a dedicated adapter.')
                    if method=='trace':blocked.append('TRACE is not supported by this client.')
                    if any(p.get('in')=='cookie' and p.get('required') for p in params.values()):blocked.append('This contract requires a cookie integration.')
                    oid=family+':'+(op.get('operationId') or method+' '+path)
                    if oid in self.operations:raise Problem('Duplicate operation identity.',500)
                    security=op.get('security',spec.get('security',[]));scopes=sorted({s for obj in security for values in obj.values() for s in values})
                    feature=feature_for(family,full_path)
                    action={'get':'View / find','head':'View metadata','post':'Create / send','put':'Update / replace','patch':'Update','delete':'Delete / deactivate','options':'View options'}.get(method,method.upper())
                    value={'id':oid,'family':family,'feature':feature,'title':op.get('summary') or op.get('operationId') or method.upper()+' '+path,'description':op.get('description','')[:8000],'method':method.upper(),'path':full_path,'schema_path':path,'params':list(params.values()),'content':content,'media':supported,'body_required':body.get('required',False),'responses':op.get('responses',{}),'scopes':scopes,'security':security,'deprecated':deprecated,'partner':family in PARTNERS or not safe,'executable':not blocked,'blocked':blocked,'write':method not in {'get','head','options'},'sensitive':bool(re.search(r'secret|credential|password',path,re.I)),'action':action}
                    self.operations[oid]=value
                    if feature not in self.features:
                        name,desc,icon=FEATURE_NAMES.get(feature,(spec.get('info',{}).get('title',feature), 'Published partner or legacy contract.','plug'))
                        self.features[feature]={'id':feature,'name':name,'description':desc,'icon':icon,'operations':[],'families':set()}
                    self.features[feature]['operations'].append(oid);self.features[feature]['families'].add(family)
    def get(self,oid):
        if not isinstance(oid,str) or oid not in self.operations:raise Problem('Choose an operation from this API catalog.',404,'UNKNOWN_OPERATION')
        return self.operations[oid]
    def public(self,op,details=False):
        out={k:copy.deepcopy(op[k]) for k in ['id','family','feature','title','method','path','scopes','deprecated','partner','executable','blocked','write','sensitive','action']}
        if details:
            spec=self.specs[op['family']]
            out.update(description=op['description'],parameters=[{**{k:v for k,v in p.items() if k!='schema'},'schema':compact(p.get('schema',{'type':p.get('type','string')}),spec)} for p in op['params']],media=op['media'],body_required=op['body_required'],schemas={m:compact(v.get('schema',{}),spec) for m,v in op['content'].items()},response_codes=list(op['responses']))
        return out
    def cards(self):
        result=[]
        preferred=['job_fields','jobs','application_fields','candidates','offer_fields','offers','users','departments','locations','hiring_processes']
        for f in self.features.values():
            ops=[self.operations[x] for x in f['operations']];active=[o for o in ops if o['executable']]
            result.append({**{k:v for k,v in f.items() if k not in {'operations','families'}},'count':len(ops),'available':len(active),'methods':[m for m in ['GET','POST','PUT','PATCH','DELETE','HEAD','OPTIONS'] if any(o['method']==m for o in active)],'families':sorted(f['families']),'reference_only':not active})
        return sorted(result,key=lambda f:(f['reference_only'],preferred.index(f['id']) if f['id'] in preferred else 100,f['name']))
    def search(self,q='',feature='',include_reference=True):
        words=re.findall(r'[a-z0-9]+',str(q).lower());result=[]
        for op in self.operations.values():
            if feature and op['feature']!=feature:continue
            if not include_reference and not op['executable']:continue
            hay=(op['title']+' '+op['path']+' '+op['id']).lower();score=sum(w in hay for w in words)
            if words and not score:continue
            result.append((score,self.public(op)))
        return [o for _,o in sorted(result,key=lambda x:(-x[0],not x[1]['executable'],x[1]['feature'],x[1]['title']))]
    def summary(self):
        ops=list(self.operations.values());active=[o for o in ops if o['executable']]
        return {'total':len(ops),'available':len(active),'reads':sum(not o['write'] for o in active),'changes':sum(o['write'] for o in active),'reference':len(ops)-len(active),'families':len(self.specs),'features':len(self.features),'snapshot':'2026-12-03','tenant_verified':False}
