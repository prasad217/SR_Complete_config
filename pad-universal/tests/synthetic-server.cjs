'use strict';
const http=require('node:http'),fs=require('node:fs'),path=require('node:path');
const copy=x=>JSON.parse(JSON.stringify(x));
class SyntheticServer{
 constructor(directory){this.directory=directory;fs.mkdirSync(directory,{recursive:true});this.file=path.join(directory,'tenant.json');this.state=fs.existsSync(this.file)?JSON.parse(fs.readFileSync(this.file)): {sequence:0,questions:[],sets:[]};this.log=[];this.faults={};this.persist();}
 persist(){fs.writeFileSync(this.file+'.tmp',JSON.stringify(this.state));fs.renameSync(this.file+'.tmp',this.file);}
 id(){return '00000000-0000-4000-8000-'+String(++this.state.sequence).padStart(12,'0');}
 async start(){this.server=http.createServer(async(req,res)=>{let chunks=[];for await(const c of req)chunks.push(c);let envelope;try{envelope=JSON.parse(Buffer.concat(chunks));}catch(_){res.writeHead(400);res.end();return;}const result=this.handle(envelope);if(result.drop){req.socket.destroy();return;}res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify(result));});await new Promise(resolve=>this.server.listen(0,'127.0.0.1',resolve));this.url='http://127.0.0.1:'+this.server.address().port;return this;}
 async close(){this.server.closeIdleConnections?.();await new Promise(resolve=>this.server.close(resolve));}
 async request(q){try{const r=await fetch(this.url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(q)});return await r.json();}catch(_){return {status:0,body:{message:'Synthetic socket response was lost after persistence.'}};}}
 field(){return {id:'country',label:'Country',criteriaKey:'COUNTRY',category:'organization',active:true,values:[{id:'v1',label:'Fixtureland',available:true,archived:false},{id:'v2',label:'Example Isles',available:true,archived:false},...Array.from({length:300},(_,i)=>({id:'country-'+i,label:'Fixtureland '+i,available:true,archived:false}))]};}
 question(o){const id=this.id();return {id,canonicalId:this.id(),name:o.name,label:o.text,type:o.type,scope:o.scope==='job_specific'?'JOB_SPECIFIC':'ORG_SPECIFIC',custom:true,deleted:false,diversity:o.diversity===true,inputSize:o.inputSize||null,metadata:o.type==='currency'?{currency:o.currency}:null,fields:o.type==='info'?null:[{name:'answer',type:o.type==='currency'?'text':o.type,required:false,multipleChoice:o.selection==='multiple',values:o.type==='select'?o.answers.map((label,i)=>({id:'answer'+i,label})):o.type==='radio'?[{id:'yes',label:'Yes'},{id:'no',label:'No'}]:o.type==='checkbox'?[{id:'confirmed',label:'Confirmed'}]:[]} ]};}
 handle(q){this.log.push(copy(q));const p=q.path.split('?')[0],u=new URL('http://fixture'+q.path),method=q.method,tag=q.tag;let result;
  if(this.faults[tag]==='401')return {status:401,body:{}};
  if(this.faults[tag]==='429')return {status:429,body:{},retryAfter:'1'};
  if(this.faults[tag]==='preSaveOnce'){delete this.faults[tag];return {status:409,body:{message:'Reconstructed draft disappeared failure; exact owned draft cancelled.',preSave:true,cleaned:true}};}
  if(method==='LOOKUP')result={status:200,body:copy(this.state.questions.filter(x=>x.scope===(q.body.scope==='job_specific'?'JOB_SPECIFIC':'ORG_SPECIFIC')&&x.name.toLowerCase()===q.body.name.toLowerCase()))};
  else if(p==='/backoffice/web/criteria/fields')result={status:200,body:[this.field()]};
  else if(p==='/backoffice/web/criteria/country/values')result={status:200,body:{values:this.field().values}};
  else if(p==='/settings/api/dictionary/currencies')result={status:200,body:['INR','USD','EUR','GBP'].map(id=>({id,name:id}))};
  else if(p==='/settings/api/screening-questions/library-questions'){const all=this.state.questions.filter(q=>q.scope==='JOB_SPECIFIC'),page=Number(u.searchParams.get('page')),size=Number(u.searchParams.get('size'));result={status:200,body:{content:all.slice(page*size,(page+1)*size),page,size,totalElements:all.length,totalPages:Math.ceil(all.length/size),elements:Math.min(size,Math.max(0,all.length-page*size))}};}
  else if(p==='/settings/api/screening-questions'&&method==='GET')result={status:200,body:copy(this.state.questions)};
  else if(p==='/settings/api/screening-questions'&&method==='UI'){
   const o=q.body.question;let saved;if(q.body.existingId){const i=this.state.questions.findIndex(item=>item.id===q.body.existingId);if(i<0)return {status:404,body:{}};saved={...this.question(o),id:this.state.questions[i].id,canonicalId:this.state.questions[i].canonicalId};this.state.questions[i]=saved;}else{saved=this.question(o);this.state.questions.push(saved);}this.persist();result={status:200,body:{saveClicked:true}};
  }else if(['/settings/api/screening-questions/jssq','/settings/api/screening-questions/org-questions'].includes(p)&&method==='POST'){const b=q.body,o={name:b.title,text:b.label,type:b.type,scope:p.endsWith('/jssq')?'job_specific':'library',diversity:b.diversity,currency:b.currency,selection:b.type==='select'?(b.selectQuestionField?.multipleChoice?'multiple':'single'):null,answers:(b.selectQuestionField?.values||[]).map(v=>v.label)};const saved=this.question(o);this.state.questions.push(saved);this.persist();result={status:200,body:{id:saved.id,canonicalQuestionId:saved.canonicalId}};}
  else if(p.startsWith('/settings/api/screening-questions/')&&method==='GET')result={status:200,body:copy(this.state.questions.find(x=>x.id===p.split('/').at(-1))||null)};
  else if(p==='/settings/api/criteria-question-sets'&&method==='GET')result={status:200,body:{questionSets:this.state.sets.map(({active,applicantPicturesEnabled,defaultSet,id,jobAdType,modifiedAt,name,orgFieldCriteriaConfiguration})=>copy({active,applicantPicturesEnabled,defaultSet,id,jobAdType,modifiedAt,name,orgFieldCriteriaConfiguration}))}};
  else if(p.startsWith('/settings/api/criteria-question-sets')&&(method==='POST'||method==='PUT')){
   const id=method==='POST'?this.id():p.split('/').at(-1),b=q.body;const saved={...copy(b),id,defaultSet:false,modifiedAt:String(++this.state.sequence),questions:b.questionAssignments.map(a=>({...copy(this.state.questions.find(q=>q.id===a.id)),required:a.required,visibleToAll:a.visibleToAll})),knockoutConfiguration:b.knockOutConfiguration};delete saved.questionAssignments;delete saved.knockOutConfiguration;
   const i=this.state.sets.findIndex(x=>x.id===id);if(i<0)this.state.sets.push(saved);else this.state.sets[i]=saved;
   if(this.faults[tag]==='422'){saved.active=false;result={status:422,body:{questionSetId:id,conflicts:[{refId:'synthetic-conflict'}]}};}else result={status:200,body:copy(saved)};this.persist();
  }else if(p.startsWith('/settings/api/criteria-question-sets/')&&method==='GET')result={status:200,body:copy(this.state.sets.find(s=>s.id===p.split('/').at(-1))||null)};
  else result={status:404,body:{message:'No synthetic contract for '+method+' '+p}};
  if(this.faults[tag]==='mismatch'&&result.body?.name)result.body.name+=' mismatch';
  if(this.faults[tag]==='lost')return {drop:true};return result;
 }
 page(all,u){const offset=Number(u.searchParams.get('pageId')||0),size=Number(u.searchParams.get('pageSize')||100);const end=offset+size;return {status:200,body:{content:copy(all.slice(offset,end)),nextPageId:end<all.length?String(end):null,totalFound:all.length}};}
}
function workbook(sheets){return {path:'synthetic.xlsx',fingerprint:'synthetic',sheets:sheets.map(s=>({state:'visible',merges:[],...s}))};}
function table(name,headers,rows,start=5,options={}){const col=n=>{let out='';for(n++;n;n=Math.floor((n-1)/26))out=String.fromCharCode(65+(n-1)%26)+out;return out;};return {name,...options,rows:[headers,...rows].map((vs,i)=>({r:start+i,cells:Object.fromEntries(vs.map((v,c)=>[col(c),{value:v,raw:v}]))}))};}
const QHEAD=['Question Name','Question Text','Question Type','Diversity','Question Category','Values','Input Size','Currency'];
const settings=()=>({modules:['screening_questions','job_specific_questions','question_sets'],mode:'Create',tenantId:'tenant-fixture',internalApproved:true,policy:{includeHiddenRows:true,diversityBlankNo:false}});
function frame(book,set=settings()){return {version:'1.1.2',runId:'synthetic-'+Date.now(),runDir:'',phase:'DISCOVER',settings:set,workbook:book,trace:[],cursor:0,reconcile:false,approvedFingerprint:''};}
async function drive(U,initial,server,options={}){let f=initial,outcomes=[],requests=0,checkpoints=0,replayHits=0,objectStarted=performance.now();for(let cycle=0;cycle<100000;cycle++){
 replayHits+=(f.trace||[]).length;
 const step=U.tick(f);f=step.frame;
 if(step.kind==='REQUEST'){
  f.trace.push({request:step.request,response:null});if(options.checkpoint){fs.writeFileSync(options.checkpoint,JSON.stringify(f));checkpoints++;}
  const response=await server.request(step.request);f.trace.at(-1).response=response;requests++;if(options.checkpoint){fs.writeFileSync(options.checkpoint,JSON.stringify(f));checkpoints++;}
 }else if(step.kind==='APPROVAL'){
  if(options.planOnly)return {frame:f,outcomes,requests,checkpoints,replayHits};f.phase='EXECUTE';f.approvedFingerprint=f.plan.fingerprint;objectStarted=performance.now();
 }else if(step.kind==='OUTCOME'){
  step.outcome.elapsedMs=performance.now()-objectStarted;outcomes.push(step.outcome);if(step.outcome.halt||step.outcome.status==='WRITE_UNCONFIRMED')return {frame:f,outcomes,requests,checkpoints,replayHits};
  if(step.outcome.record&&['CREATED_VERIFIED','UPDATED_VERIFIED','RECONCILED_VERIFIED'].includes(step.outcome.status)&&step.outcome.module.includes('questions'))f.inventory.questions=f.inventory.questions.filter(q=>q.id!==step.outcome.recordId).concat([step.outcome.record]);
  f.cursor++;f.trace=[];f.reconcile=false;objectStarted=performance.now();
 }else if(step.kind==='COMPLETE')return {frame:f,outcomes,requests,checkpoints,replayHits};else throw Error(JSON.stringify(step.error));
 }throw Error('Synthetic runner exceeded bounded cycles.');}
module.exports={SyntheticServer,workbook,table,QHEAD,settings,frame,drive};
