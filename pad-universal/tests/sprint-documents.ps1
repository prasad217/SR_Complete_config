param([string]$OutputDirectory=(Join-Path ([IO.Path]::GetTempPath()) ('sr-docs-'+[Guid]::NewGuid().ToString('N'))))
$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent;. (Join-Path $root 'src/windows.ps1')
[void][IO.Directory]::CreateDirectory($OutputDirectory);$results=New-Object 'System.Collections.Generic.List[object]'
function Assert-Doc($ok,$name){if(!$ok){throw $name};$results.Add(@{test=$name;status='PASS'})}
foreach($extension in @('.docx','.odt')){$p=Join-Path $root ('templates/documents/fictional-offer'+$extension);$r=Test-SROfferDocument $p $OutputDirectory;Assert-Doc ($r.status -eq 'VALID') ($extension+' local structure validated');Assert-Doc ($r.mergeTokens.Count -eq 2 -and $r.sha256.Length -eq 64) ($extension+' exact merge token extraction and content hash')}
Assert-Doc ((Test-SROfferDocument 'https://invalid.test/a.docx' $OutputDirectory).status -eq 'INVALID') 'Remote URL rejected'
Assert-Doc ((Test-SROfferDocument '\\invalid\share\a.docx' $OutputDirectory).status -eq 'INVALID') 'Network path rejected'
Assert-Doc ((Test-SROfferDocument 'missing.docx' $OutputDirectory).status -eq 'INVALID') 'Missing file isolated'
[IO.File]::WriteAllText((Join-Path $OutputDirectory 'empty.docx'),'')
Assert-Doc ((Test-SROfferDocument 'empty.docx' $OutputDirectory).status -eq 'INVALID') 'Empty file rejected'
[IO.File]::WriteAllBytes((Join-Path $OutputDirectory 'invalid.docx'),[byte[]](0,1,2,3))
Assert-Doc ((Test-SROfferDocument 'invalid.docx' $OutputDirectory).status -eq 'INVALID') 'Invalid ZIP rejected'
[IO.File]::WriteAllBytes((Join-Path $OutputDirectory 'signature.doc'),[byte[]](208,207,17,224,161,177,26,225))
Assert-Doc ((Test-SROfferDocument 'signature.doc' $OutputDirectory).status -eq 'INVALID') 'DOC signature alone never establishes Word document validation'
$oversize=Join-Path $OutputDirectory 'large.docx';$stream=[IO.File]::Create($oversize);$stream.SetLength(2MB+1);$stream.Dispose()
Assert-Doc ((Test-SROfferDocument $oversize $OutputDirectory).reason -match '2 MiB') 'Document size follows documented maximum'
$bad=Join-Path $OutputDirectory 'badroot.docx';$zip=[IO.Compression.ZipFile]::Open($bad,[IO.Compression.ZipArchiveMode]::Create)
foreach($pair in @(@('[Content_Types].xml','<Types/>'),@('word/document.xml','<!DOCTYPE x [<!ENTITY test SYSTEM "file:///not-read">]><document/>'))){$entry=$zip.CreateEntry($pair[0]);$writer=New-Object IO.StreamWriter($entry.Open());$writer.Write($pair[1]);$writer.Dispose()};$zip.Dispose()
Assert-Doc ((Test-SROfferDocument $bad $OutputDirectory).status -eq 'INVALID') 'Document XML rejects DTD and external entities'
$ole=Join-Path $OutputDirectory 'ole.docx';$zip=[IO.Compression.ZipFile]::Open($ole,[IO.Compression.ZipArchiveMode]::Create);[void]$zip.CreateEntry('word/embeddings/oleObject1.bin');$zip.Dispose()
Assert-Doc ((Test-SROfferDocument $ole $OutputDirectory).status -eq 'INVALID') 'Embedded OLE objects rejected per SAP Academy'
$docBook=Read-SRWorkbook (Join-Path $root 'templates/OfferTemplates_Synthetic.xlsx')
Assert-Doc ($docBook.documents.Count -eq 2 -and @($docBook.documents|Where-Object{$_.status -eq 'VALID'}).Count -eq 2) 'Saved workbook relative document paths resolve beside workbook'
foreach($item in @(@('AccessGroups_Synthetic','access_groups'),@('JobSpecificSets_Synthetic','job_specific_sets'),@('OfferTemplates_Synthetic','offer_templates'))){$b=Read-SRWorkbook (Join-Path $root ('templates/'+$item[0]+'.xlsx'));Assert-Doc ((Get-SRDetectedModules $b) -contains $item[1]) ($item[0]+' module detection')}
$report=@{passed=$results.Count;failed=0;runtime=$PSVersionTable.PSVersion.ToString();nativeWindows51='NOT_RUN';tests=$results.ToArray()};Write-SRAtomic (Join-Path $root 'results/sprint-document-tests.json') ($report|ConvertTo-Json -Depth 30);$report|ConvertTo-Json -Depth 30 -Compress
