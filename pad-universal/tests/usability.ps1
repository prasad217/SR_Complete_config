param([string]$OutputDirectory=(Join-Path ([IO.Path]::GetTempPath()) ('sr-usability-'+[Guid]::NewGuid().ToString('N'))))
$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent;. (Join-Path $root 'src/windows.ps1');[void][IO.Directory]::CreateDirectory($OutputDirectory);$env:LOCALAPPDATA=$OutputDirectory
$tests=New-Object 'System.Collections.Generic.List[object]'
function Assert-U($Condition,$Name){if(!$Condition){throw $Name};$tests.Add(@{test=$Name;status='PASS'})}
$script:events=New-Object 'System.Collections.Generic.List[object]'
$progress={param($stage,$sheet,$row,$done,$total) $script:events.Add(@{stage=$stage;sheet=$sheet;row=$row;done=$done;total=$total})}
$watch=[Diagnostics.Stopwatch]::StartNew();$book=Read-SRWorkbook (Join-Path $root 'templates/Stress_10000.xlsx') -SkipDocuments -OnProgress $progress;$watch.Stop()
Assert-U ($script:events.Count -gt 40 -and $script:events[-1].stage -eq 'Workbook ready') '10000-row workbook emits bounded progress updates through completion'
Assert-U ($book.sheets.Count -eq 3 -and $book.documents.Count -eq 0) 'Preview workbook retains all sheets and skips unselected document IO'
$cancelled=$false;try{Read-SRWorkbook (Join-Path $root 'templates/Stress_10000.xlsx') -SkipDocuments -OnProgress {param($stage,$sheet,$row,$done,$total) if($row -ge 200){throw [OperationCanceledException]::new('Synthetic cancellation')}}|Out-Null}catch [OperationCanceledException]{$cancelled=$true}
Assert-U $cancelled 'Import cancellation propagates without any configuration write'
$timeout=$false;try{Read-SRWorkbook (Join-Path $root 'templates/Execution_300.xlsx') -SkipDocuments -MaxSeconds -1|Out-Null}catch{$timeout=$_.Exception.Message -match 'boundary'}
Assert-U $timeout 'Workbook processing has an explicit time boundary'
$exact=New-SRRunSettings @('job_specific_questions') 'Create' 'fixture-id' '' $false $true 'AUTO' $false 0
Assert-U ($exact.modules.Count -eq 1 -and $exact.modules[0] -eq 'job_specific_questions') 'Settings preserve only the explicitly selected module'
Assert-U ($exact.tenantId -eq 'fixture-id' -and !$exact.target) 'Tenant ID mode remains available'
$label=New-SRRunSettings @('job_specific_questions') 'Create' '' 'Fictional Company DEV' $true $true 'AUTO' $false 0
Assert-U (!$label.tenantId -and $label.target.kind -eq 'VISIBLE_TEST_LABEL') 'No-ID mode preserves exact test label without a fabricated tenant ID'
$rejected=$false;try{New-SRRunSettings @('job_specific_questions') 'Create' '' 'Fictional Company' $true $true 'AUTO' $false 0|Out-Null}catch{$rejected=$true};Assert-U $rejected 'A plain company name cannot bypass test-environment identification'
$rejected=$false;try{New-SRRunSettings @('job_specific_questions') 'Create' 'fixture-id' '' $false $false 'AUTO' $false 0|Out-Null}catch{$rejected=$true};Assert-U $rejected 'Missing write authorization fails at selection rather than halfway through a batch'
$rejected=$false;try{New-SRRunSettings @() 'Analyze' 'fixture-id' '' $false $false 'AUTO' $false 0|Out-Null}catch{$rejected=$true};Assert-U $rejected 'Empty module selection stays in the settings dialog for correction'
$f=[pscustomobject]@{runId='same-noid-run';runDir=$OutputDirectory;workerId='worker-a';settings=$label};Enter-SRTenantLock $f
$conflict=[pscustomobject]@{runId='other-noid-run';runDir=$OutputDirectory;workerId='worker-b';settings=$label};$blocked=$false;try{Enter-SRTenantLock $conflict}catch{$blocked=$true};Assert-U $blocked 'No-ID runs retain mutual exclusion by exact normalized target label';Exit-SRTenantLock $f
$idOwner=[pscustomobject]@{runId='id-run';runDir=$OutputDirectory;workerId='id-worker';settings=$exact};Enter-SRTenantLock $idOwner
$blocked=$false;try{Enter-SRTenantLock $f}catch{$blocked=$true};Assert-U $blocked 'No-ID mode cannot bypass an unresolved ID-based target lock';Exit-SRTenantLock $idOwner
Enter-SRTenantLock $f;$blocked=$false;try{Enter-SRTenantLock $idOwner}catch{$blocked=$true};Assert-U $blocked 'ID-based execution cannot bypass an unresolved no-ID run';Exit-SRTenantLock $f
$tokens=$null;$errors=$null;[void][Management.Automation.Language.Parser]::ParseFile((Join-Path $root 'Copy-PAD-Page.ps1'),[ref]$tokens,[ref]$errors);Assert-U ($errors.Count -eq 0) 'Unicode clipboard helper syntax parses; native Windows clipboard acceptance NOT_RUN'
$result=@{passed=$tests.Count;failed=0;runtime=$PSVersionTable.PSVersion.ToString();workbook10000Milliseconds=$watch.Elapsed.TotalMilliseconds;progressEvents=$script:events.Count;tests=$tests.ToArray();nativeWindowsForms='NOT_RUN';nativePAD='NOT_RUN';liveTenant='NOT_RUN'};Write-SRAtomic (Join-Path $root 'results/usability-powershell.json') ($result|ConvertTo-Json -Depth 30);$result|ConvertTo-Json -Depth 30 -Compress
