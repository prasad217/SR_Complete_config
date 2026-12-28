function ExecuteScript(){
 if(!['https://smartrecruiters.com','https://www.smartrecruiters.com'].includes(location.origin))return '';
 const found=new Set();
 function scan(root){
  for(const e of root.querySelectorAll('*')){
   if(e.shadowRoot)scan(e.shadowRoot);
   if(e.children.length||!e.getClientRects().length||getComputedStyle(e).visibility!=='visible')continue;
   const s=e.textContent.normalize('NFKC').trim().replace(/\s+/g,' ');
   if(/^.{1,310} \([a-zA-Z0-9_-]{24,36}\)$/.test(s))found.add(s);
  }
 }
 scan(document);
 if(found.size!==1)return '';
 const b=new TextEncoder().encode([...found][0]);
 return b.length<=210?btoa(String.fromCharCode(...b)):'';
}
