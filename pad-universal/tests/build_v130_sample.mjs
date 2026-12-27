import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {Workbook,SpreadsheetFile,FileBlob} from '@oai/artifact-tool';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const w=Workbook.create({defaultFont:'Helvetica Neue'});
w.calculationSettings={...w.calculationSettings,mode:'autoNoTable',iterate:true,iterateCount:100,iterateDelta:0.001};
const specs=[
 ['Instructions','Universal configuration workbook',['Input','How to use'],[
  ['Start here','All rows are fictional examples. Replace them with client-approved values. Use Analyze first.'],
  ['Operation selector','Choose only the modules required for this run. No module is selected by default.'],
  ['Application Fields','One row per field. Standard uses an existing catalog field; Custom means a new field. Choose placements explicitly.'],
  ['Field type and validation','Use the exact tenant type. Free text supports None, Email and Custom pattern. Select types require explicit options.'],
  ['Communication Templates','One row per template language. Use a locale code and exactly one default language per template. Preserve subject and body as literal text.'],
  ['Email merge fields','Use exact approved tenant merge-field tokens. The runtime checks mandatory tokens from the type dictionary but does not invent optional tokens.'],
  ['Organization scope','Apply to all org fields = Yes is explicit. Otherwise provide exact org field headers, or set Other org fields = All to explicitly allow remaining fields.'],
  ['Duplicate company labels','Keep codes as text, including leading zeros. Provide a code and optionally the matching exact display label in the same order. Codes below are fictional.'],
  ['Access groups','At least one criterion must be restricted. Never interpret a blank as All. Use exact tenant field labels and codes.'],
  ['Current capability','Application Fields, Communication Templates and Access Groups currently produce review plans only. Save/readback must be verified before live execution.'],
  ['Tenant targeting','Non-test target needs the exact visible full tenant banner and its ID. If the banner cannot be independently verified, stop.'],
  ['Workbook layout','Copy a data row below its header. Keep headings unchanged; add Org Field: <exact tenant label> [Code] columns for additional criteria. Do not add formulas to configuration cells.']
 ],[30,103]],
 ['Application Fields','Application fields — sample inputs',['Application Field Name','Field Kind','Field Type','Field Validation Type','Validation Pattern','Values','Candidate Profile','Offer Approval Form','New Hire Form','Re-approval','Visibility','Apply to all org fields','Other org fields','Org Field: Company [Code]','SAP SF Candidate Profile/Application Field Equivalent'],[
  ['Applicant Email','Standard','Free text','Email',null,null,'Yes (Required)','No','No','No','All','Yes',null,null,'contactEmail'],
  ['Fictional employee reference','Custom','Free text','Custom pattern','^[A-Z]{2}-[0-9]{5}$',null,'Yes (Not Required)','Yes (Required)','No','Yes','Users with full access','Yes',null,null,null],
  ['Fictional start date','Custom','Date picker',null,null,null,'No','Yes (Required)','Yes (Required)','Yes','Users with full access','Yes',null,null,null],
  ['Fictional work preference','Custom','Single-select',null,null,'["On site","Hybrid","Remote"]','Yes (Not Required)','No','No','No','All','No','All','0002',null],
  ['Fictional preferred region','Custom','Region',null,null,null,'Yes (Not Required)','No','No','No','All','Yes',null,null,null],
 ],[34,15,18,22,26,36,24,24,24,16,26,21,20,26,31]],
 ['Communication Templates','Communication templates — sample inputs',['Communication Template Name','Template Type','Locale','Default Language','Email Subject','Email Body','Body Format','Apply to all org fields','Other org fields','Org Field: Company [Code]'],[
  ['Fictional application received','NORMAL_MESSAGE','en','Yes','Thank you for your application','Hello,\nThank you for applying. Our team will review your application and contact you if there is an update.\nRegards,\nRecruitment team','Plain text','Yes',null,null],
  ['Fictional application received','NORMAL_MESSAGE','en-GB','No','Thank you for your application','Hello,\nThank you for your interest. The recruitment team will review your application.\nKind regards,\nRecruitment team','Plain text','Yes',null,null],
  ['Fictional status update','NORMAL_MESSAGE','en','Yes','Update on your application','<p>Hello,</p><p>We will share an update when it is available.</p><p>Recruitment team</p>','HTML','No','All','0002'],
 ],[37,25,12,19,36,79,17,21,20,28]],
 ['Access Groups','Access groups — sample inputs',['Access Group Name','Description','Org Field: Company [Label]','Org Field: Company [Code]','Other org fields'],[
  ['Fictional company A recruiters','Restrict to the first business code','Fictional Company','0001','All'],
  ['Fictional company B recruiters','Same company label, different business code','Fictional Company','0002','All'],
  ['Fictional joint recruiters','Two exact company codes with the same display label','Fictional Company;Fictional Company','0001;0002','All'],
 ],[35,51,38,31,23]]
];
function col(i){let s='';for(;i;i=Math.floor((i-1)/26))s=String.fromCharCode(65+(i-1)%26)+s;return s}
for(const [name,title,heads,rows,widths] of specs){
 const sheet=w.worksheets.add(name),last=col(heads.length+1),end=5+rows.length;
 sheet.showGridLines=false;const content=sheet.getRange(`B2:${last}${end}`);content.format.font={name:'Helvetica Neue',size:10,color:'#233B50'};content.format.verticalAlignment='center';
 sheet.getRange('A1:A'+end).format.columnWidth=2.83203125;
 sheet.getRange('A2').values=[['x']];sheet.getRange('A2').format.font.color='#BDC9D3';sheet.getRange('B2').values=[[title]];sheet.getRange('B2').format.font.size=14;sheet.getRange('B2').format.font.bold=true;sheet.getRange(`B2:${last}2`).format.borders={bottom:{style:'thin',color:'#BACDD9'}};
 sheet.getRange('B3').values=[[name]];sheet.getRange('B3').format.font.color='#526477';
 sheet.getRangeByIndexes(4,1,rows.length+1,heads.length).values=[heads,...rows];
 const head=sheet.getRange(`B5:${last}5`);head.format={fill:'#233B50',font:{name:'Helvetica Neue',size:10,bold:true,color:'#FFFFFF'},horizontalAlignment:'center',verticalAlignment:'center',wrapText:true,rowHeight:40};
 const data=sheet.getRange(`B6:${last}${end}`);data.format.wrapText=true;data.format.rowHeight=name==='Communication Templates'?99:name==='Instructions'?38:39;
 for(let i=0;i<rows.length;i++){const r=sheet.getRange(`B${6+i}:${last}${6+i}`);if(i%2===0)r.format.fill='#EDF4F7'}
 for(let c=0;c<heads.length;c++){const range=sheet.getRangeByIndexes(0,c+1,end,1);range.format.columnWidth=widths[c];if(/\[Code\]/.test(heads[c]))sheet.getRangeByIndexes(5,c+1,rows.length,1).setNumberFormat('@')}
 if(name!=='Instructions'){sheet.freezePanes.freezeRows(5);sheet.freezePanes.freezeColumns(2);sheet.printLayout={...sheet.printLayout,orientation:'landscape',fitToPage:true,fitToWidth:1,fitToHeight:0}}
 if(name==='Application Fields'){for(const [c,choices] of Object.entries({C:['Standard','Custom'],D:['Free text','Date picker','Single-select','Multi-select','Country','Region','Number','Currency'],E:['None','Email','Custom pattern'],H:['Yes (Required)','Yes (Not Required)','No'],I:['Yes (Required)','Yes (Not Required)','No'],J:['Yes (Required)','Yes (Not Required)','No'],K:['Yes','No'],L:['All','Users with full access'],M:['Yes','No']})){sheet.getRange(c+'6:'+c+end).dataValidation={rule:{type:'list',values:choices}}}}
 if(name==='Communication Templates'){for(const [c,choices] of Object.entries({E:['Yes','No'],H:['Plain text','HTML'],I:['Yes','No']}))sheet.getRange(c+'6:'+c+end).dataValidation={rule:{type:'list',values:choices}}}
}
w.recalculate();const previews=path.join(root,'results','v130-workbook-previews');await fs.mkdir(previews,{recursive:true});
for(const [name,_,heads,rows] of specs){const chunks=heads.length>8?[[1,8],[9,heads.length]]:[[1,heads.length]];for(const [first,last] of chunks){const preview=await w.render({sheetName:name,range:`${col(first+1)}2:${col(last+1)}${5+rows.length}`,scale:1,format:'png'});await fs.writeFile(path.join(previews,name.replaceAll(' ','_')+'_'+first+'.png'),new Uint8Array(await preview.arrayBuffer()))}}
const out=path.join(root,'templates','SR_Universal_Sample_Workbook.xlsx');await (await SpreadsheetFile.exportXlsx(w)).save(out);
const reopened=await SpreadsheetFile.importXlsx(await FileBlob.load(out));
for(const [name,_,heads,rows] of specs){const actual=reopened.worksheets.getItem(name).getRangeByIndexes(4,1,rows.length+1,heads.length).values;const normalize=a=>a.map(r=>r.map(v=>v??null));if(JSON.stringify(normalize(actual))!==JSON.stringify(normalize([heads,...rows])))throw Error(name+' value mismatch');console.log(name+': '+rows.length+' rows reopened exactly');}
