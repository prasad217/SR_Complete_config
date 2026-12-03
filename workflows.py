"""Conversational versions of the two SAP Community integration patterns."""
import re
from decimal import Decimal,InvalidOperation
from catalog import Problem
from engine import rows,label,normalized
class Workflows:
    def __init__(self,a):self.a=a;self.w=a.w
    def start(self,name):
        if name not in {'job','salary'}:raise Problem('Choose job enrichment or salary calculation.')
        self.w.context={'workflow':{'name':name,'data':{},'step':'job_id' if name=='job' else 'candidate_id'}}
        return self.a.reply('What is the '+('job ID to enrich?' if name=='job' else 'candidate ID?'),collecting=True)
    def ask(self,text,choices=None):return self.a.reply(text,choices=choices or [],collecting=True)
    def answer(self,text):
        context=self.w.context['workflow'];kind=context['name'];step=context['step'];data=context['data'];low=text.strip().lower()
        if low in {'cancel','start over'}:self.w.context.clear();return self.a.reply('Workflow cancelled.')
        try:
            if step in {'candidate_id','job_id'}:
                if not re.fullmatch(r'[A-Za-z0-9_-]+',text.strip()):raise Problem('Enter an ID using letters, numbers, hyphens or underscores.')
                data[step]=text.strip()
                if step=='candidate_id':context['step']='job_id';return self.ask('What is the job ID for this application?')
                if kind=='job':
                    self.w.client.request('GET','/jobs/'+data['job_id']);context['choices']=self.w.job_lookups();data['fields']={};context['step']='job_field';return self.job_prompt()
                fields=rows(self.w.client.request('GET','/configuration/candidate-properties')['data']);context['fields']=[f for f in fields if str(f.get('type','')).upper() in {'NUMBER','CURRENCY'} and f.get('active') is not False];data['mapping']={};context['step']='ctc';return self.field_prompt('ctc')
            if kind=='job':
                if step=='job_field':
                    if low in {'done','finish','preview','confirm'}:
                        plan=self.w.enrich(data);return self.proposal(plan,'These are the job-field changes. Confirm to send them.')
                    aliases={'industry':'industry','function':'function','experience level':'experienceLevel','experience':'experienceLevel','employment type':'typeOfEmployment','type of employment':'typeOfEmployment','location':'location'}
                    key=aliases.get(low)
                    if not key:raise Problem('Choose one of the five fields, or Done.')
                    context['selected']=key
                    if key=='location':context['step']='city';return self.ask('What city should I use? For a predefined location, reply “identifier: YOUR_ID”.')
                    context['step']='job_value';return self.ask('Choose the '+low+' value.',[label(x) for x in context['choices'][key]][:12])
                if step=='job_value':
                    key=context['selected'];options=context['choices'][key];matches=[x for x in options if normalized(text) in {normalized(label(x)),normalized(x['id'])}]
                    if len(matches)!=1:return self.ask('I need one exact lookup name or ID. Choose a returned value.',[label(x) for x in options][:12])
                    data['fields'][key]=matches[0]['id'];context['step']='job_field';return self.job_prompt()
                if step=='city':
                    if low.startswith('identifier:'):
                        identifier=text.split(':',1)[1].strip()
                        if not identifier:raise Problem('Enter the predefined location identifier.')
                        data['fields']['location']={'identifier':identifier};context['step']='job_field';return self.job_prompt()
                    context['city']=text.strip();context['step']='country';return self.ask('What is the two-letter country code, for example IN?')
                if step=='country':
                    if not re.fullmatch('[A-Za-z]{2}',text.strip()):raise Problem('Use a two-letter country code.')
                    data['fields']['location']={'city':context['city'],'countryCode':text.strip().lower()};context['step']='job_field';return self.job_prompt()
            else:
                if step in {'ctc','basic','hra','special'}:
                    found=[x for x in context['fields'] if normalized(text) in {normalized(label(x)),normalized(x.get('key','')),normalized(x['id'])}]
                    if len(found)!=1:return self.ask('Reply with one exact field name or ID.',[label(x) for x in context['fields']][:12])
                    if found[0]['id'] in data['mapping'].values():raise Problem('Use a different field for CTC and each output.')
                    data['mapping'][step]=found[0]['id'];steps=['ctc','basic','hra','special'];i=steps.index(step)
                    if i<3:context['step']=steps[i+1];return self.field_prompt(steps[i+1])
                    context['step']='basic_percent';return self.ask('What percentage of CTC should become Basic salary? Use your approved company rule.')
                if step in {'basic_percent','hra_percent'}:
                    try:value=Decimal(text.strip().rstrip('%'))
                    except InvalidOperation:raise Problem('Enter a percentage from 0 to 100.') from None
                    if not value.is_finite() or not 0<=value<=100:raise Problem('Enter a percentage from 0 to 100.')
                    data[step]=str(value)
                    if step=='basic_percent':context['step']='hra_percent';return self.ask('What percentage of Basic salary should become HRA?')
                    context['step']='period';return self.ask('Are the CTC and output amounts annual or monthly?', ['Annual','Monthly'])
                if step=='period':
                    period={'annual':'ANNUAL','annually':'ANNUAL','yearly':'ANNUAL','monthly':'MONTHLY'}.get(low)
                    if not period:raise Problem('Choose Annual or Monthly. No period conversion will be applied.')
                    data['period']=period
                    values=self.w.client.request('GET',f"/candidates/{data['candidate_id']}/jobs/{data['job_id']}/properties")['data']
                    current=next((x.get('value') for x in values if x.get('id')==data['mapping']['ctc']),None) if isinstance(values,list) else values.get(data['mapping']['ctc']) if isinstance(values,dict) else None
                    if isinstance(current,dict) and current.get('code'):data['currency']=current['code'];return self.salary_ready(data)
                    context['step']='currency';return self.ask('What three-letter currency is the numeric CTC in, for example INR?')
                if step=='currency':
                    if not re.fullmatch('[A-Za-z]{3}',text.strip()):raise Problem('Enter a three-letter currency code.')
                    data['currency']=text.strip().upper();return self.salary_ready(data)
            raise Problem('This workflow needs a new conversation. Cancel and start again.')
        except Problem as e:return self.a.reply(e.message,details=e.details,collecting=True,blocked=True)
    def job_prompt(self):
        count=len(self.w.context['workflow']['data']['fields']);return self.ask(('Saved '+str(count)+' selected '+('field' if count==1 else 'fields')+'. ' if count else '')+'Which field would you like to set? Choose Done when finished.', ['Industry','Function','Experience level','Employment type','Location','Done'])
    def field_prompt(self,key):
        names={'ctc':'CTC input','basic':'Basic salary output','hra':'HRA output','special':'Special Allowance output'}
        return self.ask('Which existing application field holds the '+names[key]+'?',[label(x) for x in self.w.context['workflow']['fields']][:12])
    def salary_ready(self,data):
        plan=self.w.salary(data);self.w.salary_settings={k:v for k,v in data.items() if k not in {'candidate_id','job_id'}}
        return self.proposal(plan,'The salary breakdown is calculated from the application’s current CTC. Confirm to save the three output values.')
    def proposal(self,plan,text):
        self.w.plans[plan['id']]['assistant']=True;self.w.context={'confirm_plan':plan['id']}
        proposal={'action':plan['operation']['title'],'target':plan['path'],'values':plan['body'],'files':plan['files']}
        if plan.get('amounts'):proposal.update(amounts=plan['amounts'],currency=plan['currency'],period=plan['period'])
        return self.a.reply(text,confirm_plan=plan['id'],proposal=proposal)
