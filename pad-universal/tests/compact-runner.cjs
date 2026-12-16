'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),{performance}=require('node:perf_hooks');
const Bridge=require('../src/runtime-bridge.js');
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
function durable(file,data){const tmp=file+'.tmp',fd=fs.openSync(tmp,'w');try{fs.writeFileSync(fd,data);fs.fsyncSync(fd);}finally{fs.closeSync(fd);}fs.renameSync(tmp,file);}
function append(file,value){const fd=fs.openSync(file,'a');try{fs.writeFileSync(fd,JSON.stringify(value)+'\n');fs.fsyncSync(fd);}finally{fs.closeSync(fd);}}
async function driveCompact(U,initial,server,options={}){
 Bridge.clear();const dir=options.directory,checkpoint=path.join(dir,'checkpoint.json'),journal=path.join(dir,'journal.jsonl');fs.mkdirSync(dir,{recursive:true});let f=initial,outcomes=[],verified=[],requests=0,cpWrites=0,networkBytes=0,packets=[],objectStart=performance.now(),start=performance.now(),approvedAt=0;const times={writeMs:0,verificationMs:0,discoveryMs:0};
 const saveContext=frame=>{const text=JSON.stringify(frame),hash=sha(text),context=path.join(dir,'context-'+hash+'.json');if(!fs.existsSync(context))durable(context,text);frame.contextFile=context;frame.contextHash=hash;};saveContext(f);
 for(let cycle=0;cycle<150000;cycle++){
  const step=Bridge.tick(f,U);f=step.frame;packets.push(Buffer.byteLength(JSON.stringify(f)));
  if(step.kind==='NEED_CONTEXT'){const text=fs.readFileSync(f.contextFile);if(sha(text)!==f.contextHash)throw Error('Context integrity mismatch');f={...JSON.parse(text),...f};delete f.bridge;const map=new Map((f.inventory?.questions||[]).map(q=>[q.id,q]));for(const q of verified)map.set(q.id,q);if(f.inventory)f.inventory.questions=[...map.values()];continue;}
  if(step.kind==='REQUEST'){
   const entry={request:step.request,response:null,nonce:crypto.randomUUID()};f.trace.push(entry);if(step.request.write)append(journal,{event:'WRITE_INTENT',request:step.request,cursor:f.cursor});durable(checkpoint,JSON.stringify(f));cpWrites++;
   if(options.crashAt==='intent'&&step.request.write)return {frame:f,outcomes,crashed:true};
   const a=performance.now(),response=await server.request(step.request),elapsed=performance.now()-a;requests++;networkBytes+=Buffer.byteLength(JSON.stringify(response));if(f.phase==='DISCOVER')times.discoveryMs+=elapsed;else if(step.request.write)times.writeMs+=elapsed;else if(/verify|reconcile|422/.test(step.request.tag))times.verificationMs+=elapsed;
   if(options.crashAt==='dispatch'&&step.request.write)return {frame:f,outcomes,crashed:true};
   entry.response=response;append(journal,{event:'RECEIPT',tag:step.request.tag,status:response.status});durable(checkpoint,JSON.stringify(f));cpWrites++;
   if(options.crashAt==='receipt'&&step.request.write)return {frame:f,outcomes,crashed:true};
  }else if(step.kind==='APPROVAL'){
   saveContext(f);f.phase='EXECUTE';f.approvedFingerprint=f.plan.fingerprint;f=Bridge.compact(f);approvedAt=performance.now();objectStart=approvedAt;durable(checkpoint,JSON.stringify(f));cpWrites++;
  }else if(step.kind==='OUTCOME'){
   step.outcome.elapsedMs=performance.now()-objectStart;append(journal,{event:'OUTCOME',outcome:step.outcome});outcomes.push(step.outcome);if(step.outcome.record&&['CREATED_VERIFIED','UPDATED_VERIFIED','RECONCILED_VERIFIED'].includes(step.outcome.status)&&['screening_questions','job_specific_questions'].includes(step.outcome.module))verified.push(step.outcome.record);
   if(options.crashAt==='report')return {frame:f,outcomes,crashed:true};
   if(step.outcome.halt||step.outcome.status==='WRITE_UNCONFIRMED')return {frame:f,outcomes,requests,cpWrites};f.cursor++;f.trace=[];f.reconcile=false;durable(checkpoint,JSON.stringify(f));cpWrites++;objectStart=performance.now();
  }else if(step.kind==='COMPLETE'){
   f.phase='COMPLETE';durable(checkpoint,JSON.stringify(f));cpWrites++;const elapsed=performance.now()-start,sorted=outcomes.map(o=>o.elapsedMs).sort((a,b)=>a-b);return {frame:f,outcomes,requests,cpWrites,totalMs:elapsed,discoveryAndPlanningMs:approvedAt-start,executionMs:performance.now()-approvedAt,times,networkBytes,meanPacketBytes:packets.reduce((a,b)=>a+b,0)/packets.length,maxPacketBytes:Math.max(...packets),contextBytes:fs.statSync(f.contextFile).size,finalCheckpointBytes:fs.statSync(checkpoint).size,medianRecordMs:sorted[Math.floor(sorted.length*.5)],p95RecordMs:sorted[Math.floor(sorted.length*.95)]};
  }else throw Error(JSON.stringify(step.error));
 }throw Error('Bounded compact runner exceeded cycles.');
}
module.exports={driveCompact};
