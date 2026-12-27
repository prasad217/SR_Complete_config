function startTransfer(id,parts,length,data){
 const state=window.__srTransfer={id,result:{status:'WAIT'}};
 (async()=>{
  if(parts){
   const p=window.__SRPadFrame;
   if(!p||p.id!==id||p.parts.length!==parts||p.length!==length)throw Error('Incomplete frame upload');
   data=p.parts;
   delete window.__SRPadFrame;
  }else data=[data];
  const bytes=data.map(s=>{const b=atob(s),v=new Uint8Array(b.length);for(let i=0;i<b.length;i++)v[i]=b.charCodeAt(i);return v});
  const input=new Blob(bytes).stream().pipeThrough(new DecompressionStream('gzip'));
  const [frame,context]=JSON.parse(await new Response(input).text());
  if(context){
   if(context.runId!==frame.runId)throw Error('Workbook run identity differs');
   Object.assign(context,frame);delete context.bridge;
  }
  const tick=__SRPadTick(context||frame);
  const compressed=tick.length>12000;
  let value=tick;
  if(compressed){
   const stream=new Blob([tick]).stream().pipeThrough(new CompressionStream('gzip'));
   const raw=new Uint8Array(await new Response(stream).arrayBuffer()),chunks=[];
   for(let i=0;i<raw.length;i+=24576)chunks.push(btoa(String.fromCharCode(...raw.subarray(i,i+24576))));
   value=chunks.join('');
  }
  state.result={...__SRPadMeta(value,id),status:'READY',codec:compressed?'gzip':'plain'};
 })().catch(e=>{state.result={status:'ERROR',message:String(e.message||e)}});
 return 'STARTED';
}
