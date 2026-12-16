param([string]$ProjectRoot=(Split-Path $PSScriptRoot -Parent),[string]$TestRoot=(Join-Path ([IO.Path]::GetTempPath()) ('sr-universal-ps-'+[Guid]::NewGuid().ToString('N'))))
$ErrorActionPreference='Stop'
. (Join-Path $ProjectRoot 'src/windows.ps1')
[void][IO.Directory]::CreateDirectory($TestRoot)
$env:LOCALAPPDATA=$TestRoot
$results=New-Object 'System.Collections.Generic.List[object]'
function Assert-SR($Condition,[string]$Name){if(!$Condition){throw "Test failed: $Name"};$results.Add(@{test=$Name;status='PASS'})}
$tokens=$null;$parseErrors=$null
[void][Management.Automation.Language.Parser]::ParseFile((Join-Path $ProjectRoot 'src/windows.ps1'),[ref]$tokens,[ref]$parseErrors)
Assert-SR ($parseErrors.Count -eq 0) 'PowerShell source syntax'
$book=Read-SRWorkbook (Join-Path $ProjectRoot 'templates/Stress_10000.xlsx')
$dataRows=0;foreach($sheet in $book.sheets){$dataRows+=@($sheet.rows|Where-Object{$_.r -ge 6}).Count}
Assert-SR ($dataRows -eq 10000) 'OOXML workbook contains 10000 actual configuration and assignment rows'
Assert-SR ($book.macrosExecuted -eq $false) 'Workbook parsing never launches Excel or macros'
Assert-SR ((Get-SRDetectedModules $book).Count -eq 3) 'Module selection automatically detects all three workbook modules'
$merged=Read-SRWorkbook (Join-Path $ProjectRoot 'templates/Format_A_Merged.xlsx')
Assert-SR (@($merged.sheets|Where-Object{$_.merges.Count -gt 0}).Count -eq 1) 'Merged cell metadata preserved'
$xlsm=Join-Path $TestRoot 'read-only.xlsm';Copy-Item -LiteralPath (Join-Path $ProjectRoot 'templates/Execution_300.xlsx') -Destination $xlsm
Assert-SR ((Read-SRWorkbook $xlsm).sheets.Count -eq 1) 'XLSM extension is read as OOXML without macro execution'
$run=Join-Path $TestRoot 'run';[void][IO.Directory]::CreateDirectory($run)
$frame=[pscustomobject]@{version='1.1.2';runId='ps-test';runDir=$run;phase='EXECUTE';cursor=0;trace=@();reconcile=$false;approvedFingerprint='fixture';settings=@{tenantId='ps-fixture';mode='Create'};startedAt=[DateTime]::UtcNow.ToString('o');inventory=@{questions=@()};plan=@{ops=@(@{key='one';module='screening_questions';name='=1+1';operation='CREATE';status='READY';object=@{source=@{sheet='Synthetic';row=6}}})}}
$request=@{method='UI';path='/settings/api/screening-questions';body=@{text='"quoted" Ω'+[Environment]::NewLine+'$() is data'};transport='browser';tag='write';write=$true;tenantId='ps-fixture'}
$html=Get-Content -LiteralPath (Join-Path $ProjectRoot 'src/dashboard.html') -Raw -Encoding UTF8
$encoded=ConvertTo-SRB64 @{kind='REQUEST';frame=$frame;request=$request}
$control=Invoke-SRProcessTick $encoded $html
Assert-SR ($control.status -eq 'REQUEST') 'Write request is returned only after durable intent processing'
$checkpoint=Get-Content -LiteralPath (Join-Path $run 'checkpoint.json') -Raw|ConvertFrom-Json
Assert-SR ($checkpoint.trace.Count -eq 1 -and $null -eq $checkpoint.trace[0].response) 'Unresolved write intent survives a crash boundary'
$journal=@(Get-Content -LiteralPath (Join-Path $run 'journal.jsonl')|ForEach-Object{$_|ConvertFrom-Json})
Assert-SR ($journal[0].event -eq 'WRITE_INTENT') 'Execution journal records write intent before dispatch'
$receipt=Invoke-SRCompleteRequest $control.frameB64 (ConvertTo-SRB64 @{status=200;body=@{saveClicked=$true}})
$nextFrame=ConvertFrom-SRB64 $receipt.frameB64
Assert-SR ($nextFrame.trace[0].response.status -eq 200) 'Request receipt updates persisted checkpoint'
$outcome=@{key='one';module='screening_questions';name='=1+1';status='CREATED_VERIFIED';recordId='fictional-id';message='Independent verification';operation='CREATE'}
$control=Invoke-SRProcessTick (ConvertTo-SRB64 @{kind='OUTCOME';frame=$nextFrame;outcome=$outcome}) $html
Assert-SR ($control.status -eq 'CONTINUE') 'Verified outcome advances to next configuration'
$report=Get-Content -LiteralPath (Join-Path $run 'report.json') -Raw|ConvertFrom-Json
Assert-SR ($report.records[0].status -eq 'CREATED_VERIFIED' -and $report.records[0].recordId -eq 'fictional-id') 'JSON report matches actual verified outcome'
$csv=Import-Csv -LiteralPath (Join-Path $run 'report.csv')
Assert-SR ($csv.name -eq "'=1+1") 'CSV formula injection is escaped'
$rendered=Get-Content -LiteralPath (Join-Path $run 'dashboard.html') -Raw
Assert-SR (!$rendered.Contains("const embedded='__SR_DATA_B64__'")) 'Dashboard contains actual encoded execution data'
$nextFrame=ConvertFrom-SRB64 $control.frameB64
$done=Invoke-SRProcessTick (ConvertTo-SRB64 @{kind='COMPLETE';frame=$nextFrame}) $html
Assert-SR ($done.status -eq 'COMPLETE') 'Final report and checkpoint complete together'
Assert-SR ((Get-Content -LiteralPath (Join-Path $run 'report.json') -Raw|ConvertFrom-Json).finishedAt) 'Final report records completion time'
Assert-SR (@(Get-ChildItem -LiteralPath $TestRoot -Recurse -Filter '*.tmp').Count -eq 0) 'Atomic writes leave no temporary files'

foreach($spec in @(@{name='direct';xml='<fill><patternFill patternType="solid"><fgColor rgb="FF000000"/></patternFill></fill>'},@{name='indexed';xml='<fill><patternFill patternType="solid"><fgColor indexed="8"/></patternFill></fill>'},@{name='theme';xml='<fill><patternFill patternType="solid"><fgColor theme="0"/></patternFill></fill>'})){
    $fill=Resolve-SRFill $spec.xml @('000000','FFFFFF') $false
    Assert-SR ($fill.rgb -eq '000000' -and $fill.effectiveKnown) ('Actual OOXML '+$spec.name+' black-fill resolution')
}
$unknown=Resolve-SRFill '<fill><patternFill patternType="solid"><fgColor rgb="FF000000"/></patternFill></fill>' @() $true
Assert-SR (!$unknown.effectiveKnown) 'Conditional formatting uncertainty is explicit'
$tinted=Resolve-SRFill '<fill><patternFill patternType="solid"><fgColor theme="0" tint="0.5"/></patternFill></fill>' @('000000') $false
Assert-SR ($tinted.rgb -ne '000000') 'Theme tint is applied before black-fill policy'
$cp=Get-Content -LiteralPath (Join-Path $run 'checkpoint.json') -Raw|ConvertFrom-Json
Assert-SR ($cp.bridge -and !$cp.plan -and !$cp.inventory) 'Checkpoint excludes immutable plan and inventory'
$restored=Expand-SRContext $cp
Assert-SR ($restored.plan.ops[0].key -eq 'one') 'Hashed context restores the original plan'
$stale=$false;try{Invoke-SRCompleteRequest $receipt.frameB64 (ConvertTo-SRB64 @{status=200;body=@{}})|Out-Null}catch{$stale=$true}
Assert-SR $stale 'Duplicate or stale receipt cannot overwrite advanced checkpoint'
$savedContext=$cp.contextFile;$savedHash=$cp.contextHash
Set-SRProperty $restored 'phase' 'APPROVAL';Save-SRContext $restored
Assert-SR ((Test-Path -LiteralPath $savedContext) -and (Get-FileHash -LiteralPath $savedContext -Algorithm SHA256).Hash -eq $savedHash -and $restored.contextFile -ne $savedContext) 'New approval context cannot invalidate an older crash checkpoint'
$splitBook=@{sheets=@(@{name='Screening Questions';state='visible';rows=@(@{cells=@{A=@{value='Question'};B=@{value='Question'}}},@{cells=@{A=@{value='Name'};B=@{value='Type'}}})})}
Assert-SR ((Get-SRDetectedModules $splitBook) -contains 'screening_questions') 'Module selection detects split two-row question headings'
$guardFrame=Expand-SRContext $cp;Set-SRProperty $guardFrame 'phase' 'EXECUTE';Set-SRProperty $guardFrame 'cursor' 0
$halt=Invoke-SRProcessTick (ConvertTo-SRB64 @{kind='ERROR';frame=(Get-SRCompact $guardFrame);error=@{code='BROWSER_GUARD';message='Synthetic session expired'}}) $html
Assert-SR ($halt.status -eq 'HALTED' -and (Get-Content -LiteralPath (Join-Path $run 'report.json') -Raw|ConvertFrom-Json).records[0].code -eq 'BROWSER_GUARD') 'Browser guard errors are persisted in actual dashboard report'
Exit-SRTenantLock $guardFrame
$readResume=[pscustomobject]@{phase='EXECUTE';reconcile=$false;trace=@(@{request=@{write=$false};response=@{status=200}})}
Reset-SRResumeTrace $readResume
Assert-SR ($readResume.trace.Count -eq 0 -and !$readResume.reconcile) 'Resume discards cached read receipts so dependency checks are fresh'
$writeResume=[pscustomobject]@{phase='EXECUTE';reconcile=$false;trace=@(@{request=@{write=$true};response=@{status=200}})}
Reset-SRResumeTrace $writeResume
Assert-SR ($writeResume.trace.Count -eq 0 -and $writeResume.reconcile) 'Resume with any write intent still enters read-only reconciliation'
$reconcileResume=[pscustomobject]@{phase='EXECUTE';reconcile=$true;trace=@(@{request=@{write=$false};response=@{status=200}})}
Reset-SRResumeTrace $reconcileResume
Assert-SR ($reconcileResume.trace.Count -eq 0 -and $reconcileResume.reconcile) 'Resume cannot clear an unresolved reconciliation flag'
$reportResult=@{runtime=$PSVersionTable.PSVersion.ToString();os=[Environment]::OSVersion.ToString();nativeWindowsPAD='NOT_RUN';tests=$results.ToArray();passed=$results.Count;failed=0}
$reportResult|ConvertTo-Json -Depth 20|Set-Content -LiteralPath (Join-Path $ProjectRoot 'results/powershell-tests.json') -Encoding UTF8
Write-Output ($reportResult|ConvertTo-Json -Depth 20 -Compress)
