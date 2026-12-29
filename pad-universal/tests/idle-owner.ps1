# Offline test with isolated LOCALAPPDATA. Never use a real tenant directory.
. (Join-Path $PSScriptRoot '../src/windows.ps1')
$originalRoot=$env:LOCALAPPDATA
$tempRoot=Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString('N'))
try {
 foreach($case in @('idle','verified','noWriteError','active','pending','uncertain','bad','recent','trace')){
    $env:LOCALAPPDATA=Join-Path $tempRoot $case
    $root=Join-Path $env:LOCALAPPDATA 'SR_Universal\Runs'
    $id='20261228_082032_1234abcd'
    $run=Join-Path $root $id
    [void][IO.Directory]::CreateDirectory($run)
    $old=[pscustomobject]@{runId=$id;runDir=$run;workerId='one';phase='EXECUTE';cursor=1;trace=@();settings=@{tenantId='test'}}
    $new=[pscustomobject]@{runId='20261229_010101_11223344';runDir=(Join-Path $root '20261229_010101_11223344');workerId='two';settings=$old.settings}
    [void][IO.Directory]::CreateDirectory($new.runDir)
    Enter-SRTenantLock $old
    $lock=Get-ChildItem (Join-Path $env:LOCALAPPDATA 'SR_Universal\Locks') -Filter '*.json'
    $past=[DateTime]::UtcNow.AddMinutes(-10)
    $owner=Get-Content -LiteralPath $lock.FullName -Raw|ConvertFrom-Json
    if($case -ne 'active'){$owner.heartbeatUtc=$past.ToString('o')}
    Write-SRAtomic $lock.FullName (ConvertTo-Json $owner)
    if($case -eq 'trace'){$old.trace=@(@{request=@{write=$true}})}
    Write-SRAtomic (Join-Path $run 'checkpoint.json') (ConvertTo-Json $old -Depth 10)
    Add-SRJournal $run @{event='RUN_STARTED';settings=$old.settings}
    if($case -in @('pending','verified','uncertain')){Add-SRJournal $run @{event='WRITE_INTENT';cursor=0}}
    if($case -eq 'verified'){Add-SRJournal $run @{event='OUTCOME';outcome=@{status='CREATED_VERIFIED';recordId='1'}}}
    if($case -eq 'noWriteError'){Add-SRJournal $run @{event='OUTCOME';outcome=@{status='VALIDATION_FAILED';halt=$true}}}
    if($case -eq 'uncertain'){Add-SRJournal $run @{event='OUTCOME';outcome=@{status='WRITE_UNCONFIRMED'}}}
    if($case -eq 'bad'){Add-Content -LiteralPath (Join-Path $run 'journal.jsonl') -Value '{'}
    if($case -ne 'recent'){foreach($file in Get-ChildItem -LiteralPath $run){$file.LastWriteTimeUtc=$past}}
    $accepted=$false
    try{Enter-SRTenantLock $new;$accepted=$true}catch{if($case -in @('idle','verified','noWriteError')){throw}}
    if($accepted -ne ($case -in @('idle','verified','noWriteError'))){throw "Unexpected admission: $case"}
    if($accepted){
        Exit-SRTenantLock $new
        $blocked=$false
        try{Enter-SRTenantLock $old}catch{$blocked=$true}
        if(!$blocked){throw 'Retired worker restarted.'}
    }
    Write-Output "PASS $case"
 }
}finally{
 $env:LOCALAPPDATA=$originalRoot
 if(Test-Path -LiteralPath $tempRoot){Remove-Item -LiteralPath $tempRoot -Recurse -Force}
}
