param([string]$InputFile,[string]$OutputDirectory)
$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent;. (Join-Path $root 'src/windows.ps1')
$inputData=Get-Content -LiteralPath $InputFile -Raw -Encoding UTF8|ConvertFrom-Json;$f=$inputData.frame;$f.runDir=$OutputDirectory;$f.runId='fictional-eight-module-offline-regression';$f.settings.mode='Synthetic offline mixed lifecycle';$f.cursor=0
[void][IO.Directory]::CreateDirectory($OutputDirectory);$html=Get-Content -LiteralPath (Join-Path $root 'src/dashboard.html') -Raw -Encoding UTF8
foreach($outcome in $inputData.outcomes){Add-SRJournal $OutputDirectory @{event='OUTCOME';outcome=$outcome};Write-SRReport $f $outcome $html;$f.cursor++}
Write-SRReport $f $null $html -Final
$r=Get-Content -LiteralPath (Join-Path $OutputDirectory 'execution.json') -Raw|ConvertFrom-Json
if($r.summary.fullyVerified -ne 5 -or $r.summary.validationFailures -ne 3 -or $r.summary.eligible -ne 5 -or $r.summary.created -ne 5){throw 'Eight-module persistent report counts differ'}
$errors=@(Get-Content -LiteralPath (Join-Path $OutputDirectory 'errors.json') -Raw|ConvertFrom-Json);if($errors.Count -ne 3 -or @($errors|Where-Object{!$_.sourceRow -or !$_.suggestedCorrection}).Count){throw 'Gated module error details missing'}
foreach($name in @('execution.csv','execution.json','errors.csv','errors.json','dashboard.html')){Copy-Item -LiteralPath (Join-Path $OutputDirectory $name) -Destination (Join-Path $root ('example-run/'+$name)) -Force}
$proof=Get-Content -LiteralPath (Join-Path $root 'results/sprint-mixed-reports.json') -Raw|ConvertFrom-Json;$proof.reportVerification='PASS';$proof|ConvertTo-Json -Depth 20|Set-Content -LiteralPath (Join-Path $root 'results/sprint-mixed-reports.json') -Encoding UTF8
'Five persistent report outputs, eight module counts and per-record correction details PASS'
