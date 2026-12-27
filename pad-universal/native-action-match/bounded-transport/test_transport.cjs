'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {TextDecoder,TextEncoder}=require('node:util');
const root=fs.existsSync(path.join(__dirname,'../../runtime'))?path.join(__dirname,'../../runtime'):path.join(__dirname,'../repo/pad-universal/runtime');
const pages=fs.existsSync(path.join(__dirname,'../pages/LibraryLookupEngine.txt'))?path.join(__dirname,'../pages'):path.join(__dirname,'pages');
const source=fs.readFileSync(path.join(root,'LibraryLookupEngine.js'),'utf8');
const dispatchSource=fs.readFileSync(path.join(root,'DispatchRequest.js'),'utf8');
const pad=fs.readFileSync(path.join(pages,'LibraryLookupEngine.txt'),'utf8').replace(/\r\n/g,'\n');
const meta=pad.match(/\$meta=@\\'\n([\s\S]+?)\n\\'@/)[1].replace(/\\([\\'"])/g,'$1').replace(/%%/g,'%');
const id='0123456789abcdef0123456789abcdef';
const enc=x=>Buffer.from(JSON.stringify(x),'utf8').toString('base64');
const dec=x=>JSON.parse(Buffer.from(x,'base64').toString('utf8'));
function browser(){const c=vm.createContext({TextDecoder,TextEncoder,atob:x=>Buffer.from(x,'base64').toString('binary'),btoa:x=>Buffer.from(x,'binary').toString('base64'),unescape,encodeURIComponent,console,location:{protocol:'https:',hostname:'smartrecruiters.com',pathname:'/settings/screening-questions/library'},document:{querySelectorAll:()=>[]}});vm.runInContext('window=globalThis',c);return c}
function execute(c,s){return vm.runInContext(s+'\nExecuteScript()',c)}
function wrapped(packet,staged=false){
 const marker="const frame=decode('__SR_FRAME_PACKET__');";
 const parts=Math.ceil(packet.length/65536);
 const replacement=staged?`const p=window.__SRPadFrame;if(!p||p.id!=='${id}'||p.parts.length!==${parts}||p.length!==${packet.length})throw Error('Incomplete frame upload');const frame=decode(p.parts.join(''));delete window.__SRPadFrame;`:`const frame=decode('${packet}');`;
 return 'function ExecuteScript(){\n'+source.replace(marker,replacement).replace('function ExecuteScript() {','function __SRPadTick() {')+'\n'+meta+`\nreturn JSON.stringify(__SRPadMeta(__SRPadTick(),'${id}'));}`;
}
function upload(c,packet){
 const chunks=packet.match(/.{1,65536}/g);
 chunks.forEach((s,i)=>assert.equal(execute(c,`function ExecuteScript(){const id='${id}',i=${i},s='${s}';if(i===0)window.__SRPadFrame={id,parts:[],length:0};const p=window.__SRPadFrame;if(!p||p.id!==id||p.parts.length!==i)throw Error('Frame chunk order differs');p.parts.push(s);p.length+=s.length;return 'OK';}`),'OK'));
 return chunks.length;
}
function retrieve(c,m){if(m.lastIndex<0)return m.inlineB64;
 let s='';for(let i=0;i<=m.lastIndex;i++){s+=execute(c,`function ExecuteScript(){const p=window.__SRPadOutput;if(!p||p.id!=='${m.id}'||p.value.length!==${m.length})throw Error('Output transfer changed');return p.value.slice(${i}*12000,(${i}+1)*12000);}`)}assert.equal(s.length,m.length);return s
}
const compact={bridge:true,version:'1.3.3',runId:'fixture',runDir:'C:\\Fixture',phase:'DISCOVER',cursor:0,trace:[],settings:{modules:['offer_templates'],mode:'Analyze',tenantId:'test123',policy:{}}};
test('exact NEED_CONTEXT result is preserved by inline wrapper',()=>{const packet=enc(compact);const plain=execute(browser(),source.replace('__SR_FRAME_PACKET__',packet));const c=browser(),m=JSON.parse(execute(c,wrapped(packet)));assert.deepEqual(dec(retrieve(c,m)),dec(plain));assert.equal(dec(plain).kind,'NEED_CONTEXT')});
test('multi-megabyte context and output preserved byte-for-byte in original engine',()=>{const large={...compact,blob:'Synthetic demonstration '.repeat(150000)};const packet=enc(large);const base=execute(browser(),source.replace('__SR_FRAME_PACKET__',packet));const c=browser();assert.ok(upload(c,packet)>20);const m=JSON.parse(execute(c,wrapped(packet,true)));assert.ok(m.lastIndex>20);assert.deepEqual(dec(retrieve(c,m)),dec(base));assert.equal(c.__SRPadFrame,undefined)});
test('missing and out-of-order frame upload fails before original engine',()=>{const packet=enc({...compact,blob:'X'.repeat(200000)}),c=browser();assert.throws(()=>execute(c,wrapped(packet,true)),/Incomplete frame upload/);upload(c,packet);c.__SRPadFrame.parts.pop();assert.throws(()=>execute(c,wrapped(packet,true)),/Incomplete frame upload/)});
test('oversized output is refused before transfer',()=>{const c=browser();assert.throws(()=>vm.runInContext(meta+";__SRPadMeta({length:536870913},'x')",c),/oversized/)});
test('dispatch nonce and original response codec are kept',()=>{assert.match(dispatchSource,/f\.trace\?\.\[f\.trace\.length-1\]\?\.nonce/);const c=browser();const response=enc({status:200,body:{payload:'Y'.repeat(50000)}});const adapter=`function ExecuteScript(){function __SRPadDispatch(){return JSON.stringify({pending:false,responseB64:'${response}'})}\n${meta}\nconst r=JSON.parse(__SRPadDispatch());if(r.pending)return JSON.stringify({pending:true});return JSON.stringify({pending:false,...__SRPadMeta(r.responseB64,'${id}')});}`;const m=JSON.parse(execute(c,adapter));assert.equal(m.pending,false);assert.equal(retrieve(c,m),response)});

test('full hydrated workbook enters real planning engine with identical approval result',()=>{
 const hydrated={...compact,bridge:undefined,workbook:{path:'synthetic.xlsx',fingerprint:'fixture',sheets:[],documents:[]},padding:'Synthetic file data '.repeat(20000)};
 const packet=enc(hydrated),baseline=execute(browser(),source.replace('__SR_FRAME_PACKET__',packet));
 const c=browser();upload(c,packet);const actual=retrieve(c,JSON.parse(execute(c,wrapped(packet,true))));
 assert.deepEqual(dec(actual),dec(baseline));assert.equal(dec(actual).kind,'APPROVAL');
});

test('compressed discovery above previous limit through real ExecuteScript and report return',async()=>{
 const z=require('node:zlib'),c=browser();
 Object.assign(c,{Response,Blob,CompressionStream,DecompressionStream});
 const disk={...compact,bridge:undefined,workbook:{path:'fixture.xlsx',fingerprint:'sample',sheets:[],documents:[],padding:'x'.repeat(52*1024*1024)},retained:'test'.repeat(20000)};
 const raw=JSON.stringify([compact,disk]),packet=z.gzipSync(raw).toString('base64');
 assert.ok(raw.length*4/3>67108864);
 const n=upload(c,packet);
 const code='function ExecuteScript(){\n'+source.replace("const frame=decode('__SR_FRAME_PACKET__');","const frame=inputFrame;").replace("function ExecuteScript() {","function __SRPadTick(inputFrame) {")+'\n'+meta+"\nreturn startTransfer('"+id+"',"+n+","+packet.length+",'');}";
 assert.equal(execute(c,code),'STARTED');
 for(let i=0;i<500&&c.__srTransfer.result.status==='WAIT';i++)await new Promise(r=>setTimeout(r,10));
 const m=c.__srTransfer.result;assert.equal(m.status,'READY',m.message);assert.equal(m.codec,'gzip');
 const tick=dec(z.gunzipSync(Buffer.from(retrieve(c,m),'base64')).toString());
 assert.equal(tick.kind,'APPROVAL');assert.equal(tick.frame.retained,disk.retained);
 console.log('old Base64 chars',Math.ceil(raw.length/3)*4,'compressed chars',packet.length,'chunks',n);
});
