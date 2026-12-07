"""Conversation-driven inputs derived from the selected official API operation."""
import copy,json,re
from catalog import Problem,deref,compact,validate
from engine import label,normalized,redact
MISSING=object()
def merge_schema(schema,spec):
    s=deref(schema,spec)
    if not isinstance(s,dict):return {}
    if 'allOf' not in s:return s
    out={**s,'properties':dict(s.get('properties',{})),'required':list(s.get('required',[]))}
    for part in s['allOf']:
        p=merge_schema(part,spec);out['properties'].update(p.get('properties',{}));out['required']+=p.get('required',[]);out['type']=out.get('type') or p.get('type')
    out.pop('allOf',None);return out
def friendly(name):
    special={'label':'field label','visible':'visibility','category':'field category','id':'record ID','jobId':'job ID','candidateId':'candidate ID','job_id':'job ID','candidate_id':'candidate ID','firstName':'first name','lastName':'last name','attachmentType':'attachment type'}
    return special.get(name,re.sub(r'(?<!^)([A-Z])',r' \1',name).replace('_',' ').lower())
def at(data,path):
    for key in path:
        if not isinstance(data,dict) or key not in data:return MISSING
        data=data[key]
    return data
def put(data,path,value):
    for key in path[:-1]:data=data.setdefault(key,{})
    data[path[-1]]=value
def parse_value(text,schema,spec):
    s=merge_schema(schema,spec);typ=s.get('type');text=text.strip()
    if 'enum' in s:
        exact=[v for v in s['enum'] if str(v).lower()==text.strip('"\'').lower()]
        if len(exact)==1:return exact[0]
        if typ=='boolean':pass
        else:raise Problem('Choose one of: '+', '.join(map(str,s['enum'])))
    if typ=='boolean':
        if text.lower() in {'true','yes','y','visible','on'}:return True
        if text.lower() in {'false','no','n','hidden','off'}:return False
        raise Problem('Please answer Yes or No.')
    if typ in {'number','integer'}:
        try:v=json.loads(text)
        except ValueError:raise Problem('Enter a number.') from None
        if isinstance(v,bool) or not isinstance(v,(int,float)):raise Problem('Enter a number.')
        validate(v,s,spec);return v
    if text.lower()=='null' and (s.get('nullable') or typ=='null' or isinstance(typ,list) and 'null' in typ):return None
    if typ=='array':
        if text.startswith('['):
            try:v=json.loads(text)
            except ValueError:raise Problem('The list could not be read. Use one value per line or valid JSON.') from None
        elif merge_schema(s.get('items',{}),spec).get('type') in {'string','number','integer'}:v=[parse_value(x,s.get('items',{}),spec) for x in re.split(r'\n|,',text) if x.strip()]
        else:raise Problem('This action needs a list of structured items. Paste the values as a JSON array; no form is needed.')
        validate(v,s,spec);return v
    if typ=='object' or s.get('properties') or s.get('oneOf') or s.get('anyOf'):
        try:v=json.loads(text)
        except ValueError:raise Problem('This value has a structured API shape. Paste it as JSON, or enable Local AI for broader interpretation.') from None
        validate(v,s,spec);return v
    if text.startswith('"'):
        try:v=json.loads(text)
        except ValueError:v=text
    elif not typ and text.startswith(('{','[')):
        try:v=json.loads(text)
        except ValueError:raise Problem('This JSON value could not be read.') from None
    else:v=text
    validate(v,s,spec);return v
class Wizard:
    def __init__(self,assistant):self.a=assistant;self.w=assistant.w
    def start(self,oid,prefill=None):
        op=self.w.catalog.get(oid)
        if self.w.read_only and op['write']:return self.a.reply('Read-only lock: only viewing and searching are allowed.',blocked=True)
        if not op['executable']:return self.a.reply(' '.join(op['blocked']),blocked=True)
        if op['sensitive']:return self.a.reply('This API exposes a credential. Use Advanced API tools to explicitly acknowledge sensitive output.',open_reference=oid)
        request=copy.deepcopy(prefill or {})
        if set(request)-{'path_params','query','headers','body','files','content_type'}:raise Problem('Only this operation’s declared inputs can be prefilled.')
        self.w.context={'wizard':{'operation_id':oid,'request':request,'stage':'collect'}}
        return self.advance(introduction='Let’s '+op['title'].rstrip('.').lower()+'. ')
    def pending(self,prompt,question,choices=None):
        self.w.context['wizard']['pending']=prompt
        return self.a.reply(question,choices=choices or [],collecting=True,operation_id=self.w.context['wizard']['operation_id'])
    def required_body(self,schema,value,path=(),depth=0):
        op=self.w.catalog.get(self.w.context['wizard']['operation_id']);spec=self.w.catalog.specs[op['family']];s=merge_schema(schema,spec)
        if depth>10:return (path,s) if value is MISSING else None
        if s.get('oneOf') or s.get('anyOf'):return (path,s) if value is MISSING else None
        if s.get('type')=='object' or 'properties' in s:
            if value is not MISSING and not isinstance(value,dict):return None
            if value is MISSING and path and not s.get('required'):return (path,s)
            for name in s.get('required',[]):
                child=s.get('properties',{}).get(name,{})
                if merge_schema(child,spec).get('readOnly'):continue
                v=value.get(name,MISSING) if isinstance(value,dict) else MISSING
                pending=self.required_body(child,v,path+(name,),depth+1)
                if pending:return pending
            return None
        return (path,s) if value is MISSING else None
    def advance(self,introduction=''):
        wizard=self.w.context['wizard'];op=self.w.catalog.get(wizard['operation_id']);request=wizard['request'];spec=self.w.catalog.specs[op['family']]
        for p in op['params']:
            group={'path':'path_params','query':'query','header':'headers'}.get(p.get('in'))
            if not group or not p.get('required') or p['name'] in request.get(group,{}):continue
            schema=p.get('schema',{'type':'string'});choices=self.choices(schema,spec)
            question=introduction+'What is the '+friendly(p['name'])+'?'
            if op['feature']=='job_fields' and p['name']=='id':question=introduction+'Which job field should I use? You can give its name, key or ID.'
            return self.pending({'kind':'parameter','group':group,'name':p['name'],'schema':schema},question,choices)
        media=request.get('content_type') or (op['media'][0] if op['media'] else None)
        if media:
            request['content_type']=media;schema=op['content'][media].get('schema',{});s=merge_schema(schema,spec)
            if media=='application/json-patch+json' and 'body' not in request:
                if op['feature']=='job_fields' and op['schema_path']=='/configuration/job-properties/{id}':return self.pending({'kind':'patch_path'},introduction+'What would you like to change on this field?', ['Label','Key','Visible','Required','Active'])
                return self.pending({'kind':'body','path':[],'schema':schema},introduction+'What changes should I send? This API uses JSON Patch; paste the change list as JSON. Local AI can also prepare broader requests.')
            if media in {'application/octet-stream','application/pdf'}:
                if not request.get('files',{}).get('file'):return self.pending({'kind':'file','name':'file'},introduction+'Attach the file you want to upload.')
            else:
                if media=='multipart/form-data':
                    request.setdefault('body',{})
                    for name,child in s.get('properties',{}).items():
                        if merge_schema(child,spec).get('format')=='binary' and not request.get('files',{}).get(name):return self.pending({'kind':'file','name':name},introduction+'Attach '+friendly(name)+' to continue.')
                pending=self.required_body(schema,request.get('body',MISSING))
                if pending:
                    path,child=pending
                    if media=='multipart/form-data' and child.get('format')=='binary':
                        if request.get('files',{}).get(path[-1]):pending=None
                    if pending:
                        name=path[-1] if path else 'request values';question=introduction+('What '+friendly(name)+' should I use?' if path else 'What values should I send? Paste the structured request as JSON.')
                        if name=='label':question=introduction+'What label should the field have?'
                        if name=='category':question=introduction+'Should this be a job field or an organization field?'
                        if name=='visible':question=introduction+'Should the field be visible?'
                        return self.pending({'kind':'body','path':list(path),'schema':child},question,self.choices(child,spec))
                if 'body' not in request and (s.get('type')=='object' or s.get('properties')):request['body']={}
                elif 'body' not in request and op['body_required']:return self.pending({'kind':'body','path':[],'schema':schema},introduction+'What values should I send?')
        wizard.pop('pending',None);return self.finish()
    @staticmethod
    def choices(schema,spec):
        s=merge_schema(schema,spec)
        if s.get('enum') and len(s['enum'])<=12:return [str(x) for x in s['enum']]
        if s.get('type')=='boolean':return ['Yes','No']
        return []
    def answer(self,text,files=None):
        wizard=self.w.context.get('wizard')
        if not wizard:return None
        if text.lower().strip(' .!?') in {'cancel','start over'}:self.w.context.clear();return self.a.reply('Cancelled. Choose another action or ask a question.')
        op=self.w.catalog.get(wizard['operation_id']);spec=self.w.catalog.specs[op['family']];p=wizard.get('pending');request=wizard['request']
        if not p:return self.advance()
        try:
            if p['kind']=='file':
                if not isinstance(files,dict) or not files:return self.a.reply('Use Attach file to choose the file for this action.',collecting=True)
                upload=next(iter(files.values()));request.setdefault('files',{})[p['name']]=upload
                request.setdefault('body',{})[p['name']]=upload.get('name','upload.bin')
            elif p['kind']=='patch_path':
                match=re.fullmatch(r'(?:set\s+|change\s+)?(?:the\s+)?(label|key|visible|required|active)(?:\s+(?:to|as|=)\s*(.+))?',text.strip(),re.I)
                if not match:return self.a.reply('Choose Label, Key, Visible, Required or Active, or cancel.',choices=['Label','Key','Visible','Required','Active'],collecting=True)
                name=match[1].lower();schema={'type':'boolean'} if name in {'visible','required','active'} else {'type':'string'}
                if not match[2]:return self.pending({'kind':'patch_value','name':name,'schema':schema},'What should '+friendly(name)+' be?',self.choices(schema,spec))
                request['body']=[{'op':'add','path':'/'+name,'value':parse_value(match[2],schema,spec)}]
            elif p['kind']=='patch_value':request['body']=[{'op':'add','path':'/'+p['name'],'value':parse_value(text,p['schema'],spec)}]
            elif p['kind']=='parameter':
                value=parse_value(text,p['schema'],spec)
                if op['feature']=='job_fields' and p['name']=='id':
                    found=self.w.field_search('job',str(value),True)
                    if len(found['exact_matches'])==1:value=str(found['exact_matches'][0]['id'])
                    elif len(found['exact_matches'])>1:return self.a.reply('More than one field matches. Reply with its exact ID.',fields=found['exact_matches'],source_path=found['source_path'],collecting=True)
                    elif found['complete']:return self.a.reply('No exact field matched. Reply with another name, key or ID, or cancel.',fields=found['related_matches'],source_path=found['source_path'],collecting=True)
                request.setdefault(p['group'],{})[p['name']]=value
            else:
                value=parse_value(text,p['schema'],spec)
                if p['path']:put(request.setdefault('body',{}),p['path'],value)
                else:request['body']=value
            return self.advance()
        except Problem as e:return self.a.reply(e.message,code=e.code,status=e.status,details=e.details,choices=self.choices(p.get('schema',{}),spec),collecting=True,blocked=True)
    def finish(self):
        wizard=self.w.context['wizard'];op=self.w.catalog.get(wizard['operation_id']);request=copy.deepcopy(wizard['request']);data={'operation_id':op['id'],**request}
        # Preparing is deterministic and performs full contract validation before any write.
        if not op['write']:
            result=self.w.read(data);self.w.context.clear();return self.a.reply('Read completed. '+('These are demo records.' if self.w.mode=='demo' else 'These values came from your connected instance.'),result=result)
        if op['feature']=='job_fields' and op['method']=='POST' and op['schema_path']=='/configuration/job-properties':
            name=request.get('body',{}).get('label','');existing=self.w.field_search('job',name,True)
            if existing['exact_matches']:
                wizard['request'].get('body',{}).pop('label',None)
                return self.pending({'kind':'body','path':['label'],'schema':{'type':'string'}},'A job field named “'+str(name)+'” already exists. Give a different label, or cancel.')
        plan=self.w.prepare(data);self.w.plans[plan['id']]['assistant']=True;self.w.context={'confirm_plan':plan['id']}
        if self.w.mode=='live' and self.w.review_live_writes:
            return self.confirm(plan['id'])
        auto=op['feature']=='job_fields' and ((op['method']=='POST' and op['schema_path'] in {'/configuration/job-properties','/configuration/job-properties/{id}/values'}) or (op['method']=='PATCH' and op['schema_path']=='/configuration/job-properties/{id}'))
        if auto and (self.w.mode=='demo' or self.w.writes and self.w.verified):return self.confirm(plan['id'])
        message='I have the required details. Confirm this action to send it.'
        if self.w.mode=='live' and (not self.w.writes or not self.w.verified):message='The request is ready. Enable live changes for the verified company in Connection, then confirm here.'
        return self.a.reply(message,confirm_plan=plan['id'],proposal={'action':op['title'],'target':plan['path'],'values':plan['body'],'files':plan['files']})
    def confirm(self,identifier):
        p=self.w.plan(identifier)
        if self.w.mode=='live' and self.w.review_live_writes:
            message='Open Review change to check the destination and approve this write.'
            if not self.w.writes:
                message='Enable live changes in Connection, then open Review change to approve this write.'
            return self.a.reply(message,plan_id=identifier)
        op=p['request']['op'];result=self.w.apply({'plan_id':identifier,'confirmed':True,'confirmation':p['public']['confirmation']});self.w.context.clear()
        prefix='Created' if op['method']=='POST' else 'Updated' if op['method'] in {'PATCH','PUT'} else 'Submitted'
        name=label(result['data']) if isinstance(result.get('data'),dict) else ''
        text=prefix+(' “'+name+'”' if name else '')+'. '+result['verification']
        if self.w.mode=='demo':text='Demo: '+text
        return self.a.reply(text,result=result,completed=True)
