import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {Workbook,SpreadsheetFile,FileBlob} from '@oai/artifact-tool';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const specs=[
 ['AccessGroups_Synthetic','Access Groups',['Access Group Name','Description','Country','Department'],[['Fictional reviewers','Fictional restricted group','Fixtureland','All'],['Fictional approvers','Fictional multi-value group','Fixtureland;Exampleland','Fictional Department']]],
 ['JobSpecificSets_Synthetic','Job Specific Sets',['Job Specific Question Set Name','Question Name','Required','Position'],[['Fictional Job Set','Fictional Job Question A','Yes',1],['Fictional Job Set','Fictional Job Question B','No',2]]],
 ['OfferTemplates_Synthetic','Offer Templates',['Template Name','Document Path','Language','Availability','Merge Fields'],[['Fictional Offer A','documents/fictional-offer.docx','English','Internal','FirstName;LastName'],['Fictional Offer B','documents/fictional-offer.odt','English','Internal','FirstName;LastName']]]
];
for(const [name,tab,headers,rows] of specs){const w=Workbook.create(),s=w.worksheets.add(tab),last=String.fromCharCode(66+headers.length-1);s.showGridLines=false;
 s.getRange(`B2:${last}8`).format.font={name:'Helvetica Neue',size:10};s.getRange(`B2:${last}8`).format.verticalAlignment='center';
 s.getRange('B2').values=[[tab+' synthetic inputs']];s.getRange('B2').format.font.size=14;s.getRange(`B2:${last}2`).format.borders={bottom:{style:'thin',color:'#C2D3DF'}};s.getRange('B3').values=[[tab]];
 s.getRangeByIndexes(4,1,1+rows.length,headers.length).values=[headers,...rows];s.getRange(`B5:${last}5`).format={fill:'#233B50',font:{name:'Helvetica Neue',size:10,bold:true,color:'#FFFFFF'},horizontalAlignment:'center',verticalAlignment:'center',wrapText:true,rowHeight:28};
 s.getRange(`B6:${last}7`).format={fill:'#FFF4D5',wrapText:true,rowHeight:28};
 for(let c=0;c<headers.length;c++)s.getRangeByIndexes(0,c+1,8,1).format.columnWidth=headers[c]==='Document Path'?44:headers[c].includes('Name')?35:29;
 s.getRange('A1:A8').format.columnWidth=2.83203125;s.freezePanes.freezeRows(5);s.freezePanes.freezeColumns(2);w.recalculate();
 await fs.mkdir(path.join(root,'results/workbook-previews'),{recursive:true});const preview=await w.render({sheetName:tab,range:`B2:${last}8`,scale:1.2,format:'png'});await fs.writeFile(path.join(root,'results/workbook-previews',name+'.png'),new Uint8Array(await preview.arrayBuffer()));
 const file=path.join(root,'templates',name+'.xlsx');await(await SpreadsheetFile.exportXlsx(w)).save(file);
 const saved=await SpreadsheetFile.importXlsx(await FileBlob.load(file));const values=saved.worksheets.getItem(tab).getRangeByIndexes(4,1,rows.length+1,headers.length).values;if(JSON.stringify(values)!==JSON.stringify([headers,...rows]))throw Error(name+' saved values differ');
 await fs.writeFile(path.join(root,'results',name+'.inspection.json'),(await saved.inspect({kind:'region',sheetId:tab,range:`B5:${last}7`,maxChars:2500,tableMaxRows:3,tableMaxCols:5})).ndjson);console.log(name+' exported and independently reopened');
}
