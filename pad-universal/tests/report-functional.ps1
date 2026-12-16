param([string]$ProjectRoot=(Split-Path $PSScriptRoot -Parent),[string]$OutputDirectory=(Join-Path ([IO.Path]::GetTempPath()) ('sr-functional-report-'+[Guid]::NewGuid().ToString('N'))))
$ErrorActionPreference='Stop'
. (Join-Path $ProjectRoot 'src/windows.ps1')
[void][IO.Directory]::CreateDirectory($OutputDirectory)
$m=Get-Content -LiteralPath (Join-Path $ProjectRoot 'results/question-set-mixed-batch.json') -Raw|ConvertFrom-Json
$ops=@($m.outcomes|ForEach-Object{@{key=$_.key;name=$_.name;module=$_.module;operation=$_.operation;status='READY';report=$_.details;object=@{source=$_.source;data=@{}}}})
$f=[pscustomobject]@{version='1.1.2';runId='executed-functional-report';runDir=$OutputDirectory;phase='EXECUTE';cursor=0;settings=@{mode='Synthetic mixed-batch regression'};startedAt=[DateTime]::UtcNow.ToString('o');plan=@{workbookName='mixed-functional.xlsx';ops=$ops;issues=@()}}
$html=Get-Content -LiteralPath (Join-Path $ProjectRoot 'src/dashboard.html') -Raw
Write-SRReport $f $null $html
foreach($out in $m.outcomes){Add-SRJournal $OutputDirectory @{event='OUTCOME';outcome=$out}}
$f.cursor=$m.outcomes.Count
Write-SRReport $f $null $html -Final
$r=Get-Content -LiteralPath (Join-Path $OutputDirectory 'execution.json') -Raw|ConvertFrom-Json
$checks=@()
function Assert-Functional($c,$name){if(!$c){throw ('Functional report test failed: '+$name)};$script:checks+=@{test=$name;status='PASS'}}
Assert-Functional ($r.summary.created -eq 4 -and $r.summary.alreadyExisting -eq 1) 'Created and already-existing counters reflect actual persistent outcomes'
Assert-Functional ($r.summary.duplicatesSkipped -eq 2 -and $r.summary.conflicts -eq 1 -and $r.summary.validationFailures -eq 2) 'Duplicate conflict and validation counters are independent'
Assert-Functional ($r.summary.activationFailures -eq 1 -and $r.summary.unresolved -eq 0) 'Verified inactive activation failure is distinguished from uncertainty'
Assert-Functional ($r.summary.redundantAssignmentsDeduplicated -eq 1) 'Exact assignment deduplication is explicitly counted'
$errors=@(Get-Content -LiteralPath (Join-Path $OutputDirectory 'errors.json') -Raw|ConvertFrom-Json)
Assert-Functional ($errors.Count -eq 7 -and @($errors|Where-Object{$_.severity -eq 'INFO'}).Count -eq 1) 'Separate error JSON contains each error and deduplication notice'
$activation=@($errors|Where-Object{$_.errorCategory -eq 'ACTIVATION_CONFLICT'})[0]
Assert-Functional ($activation.systemId -and $activation.activationStatus -match 'FAILED' -and $activation.verificationStatus -eq 'VERIFIED_INACTIVE') 'Activation report preserves system identity and independent readback status'
Assert-Functional ($activation.workbook -eq 'mixed-functional.xlsx' -and $activation.worksheet -and $activation.sourceRow -and $activation.organization -and $activation.questions -and $activation.suggestedCorrection) 'Error report contains source organization question identity and correction details'
Assert-Functional (@(Import-Csv -LiteralPath (Join-Path $OutputDirectory 'execution.csv')).Count -eq 10 -and @(Import-Csv -LiteralPath (Join-Path $OutputDirectory 'errors.csv')).Count -eq 7) 'Separate execution and error CSV reports match actual records'
foreach($name in @('execution.json','execution.csv','errors.json','errors.csv','dashboard.html')){Copy-Item -LiteralPath (Join-Path $OutputDirectory $name) -Destination (Join-Path $ProjectRoot ('results/question-set-mixed-'+$name)) -Force}
@{passed=$checks.Count;failed=0;tests=$checks;runtime=$PSVersionTable.PSVersion.ToString();nativePAD='NOT_RUN'}|ConvertTo-Json -Depth 20|Set-Content (Join-Path $ProjectRoot 'results/functional-report-tests.json') -Encoding UTF8
Write-Output ($checks|ConvertTo-Json -Depth 10 -Compress)
