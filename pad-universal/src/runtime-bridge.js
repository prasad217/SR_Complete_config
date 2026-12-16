/* Small PAD packets; immutable workbook/plan data stays in browser memory and a hashed context file. */
(function(root){'use strict';const cache=new Map();
const fields=['version','runId','runDir','phase','settings','cursor','trace','reconcile','approvedFingerprint','startedAt','objectStartedAt','contextFile','contextHash','workerId','resumeConfirmedStop'];
function compact(frame){const out={bridge:true};for(const k of fields)if(frame[k]!==undefined)out[k]=frame[k];out.objectKey=frame.plan?.ops?.[frame.cursor]?.key||'discovery';return out;}
function tick(input,U=root.SRUniversal){let frame;
 if(input.bridge){frame=cache.get(input.runId);if(!frame)return {kind:'NEED_CONTEXT',frame:input};for(const k of fields)if(input[k]!==undefined)frame[k]=input[k];}
 else{frame=input;cache.set(frame.runId,frame);}
 const step=U.tick(frame);cache.set(frame.runId,step.frame);
 if(step.kind==='OUTCOME'&&step.outcome?.record&&['CREATED_VERIFIED','UPDATED_VERIFIED','RECONCILED_VERIFIED'].includes(step.outcome.status)&&['screening_questions','job_specific_questions'].includes(step.outcome.module)){const records=frame.inventory.questions;const i=records.findIndex(q=>q.id===step.outcome.recordId);if(i<0)records.push(step.outcome.record);else records[i]=step.outcome.record;}
 if(step.kind!=='APPROVAL')step.frame=compact(step.frame);return step;
}
const api={tick,compact,clear:()=>cache.clear()};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.SRBridge=api;
})(typeof globalThis!=='undefined'?globalThis:this);
