# q10 web bootstrap. Browser sends credentials only to the local listener. The new run is created after selection.
function Get-SRPublicTargetUrl($Settings){
    if(@($Settings.modules|Where-Object{$_ -in @('screening_questions','job_specific_questions','question_sets')}).Count){return 'https://www.smartrecruiters.com/settings/screening-questions/library'}
    if($Settings.modules -contains 'communication_templates'){return 'https://www.smartrecruiters.com/settings/templates/communication-templates'}
    if($Settings.modules -contains 'application_fields'){return 'https://www.smartrecruiters.com/settings/configuration/application-fields'}
    if($Settings.modules -contains 'access_groups'){return 'https://www.smartrecruiters.com/settings/permissions/access-groups'}
    return 'https://www.smartrecruiters.com/settings/'
}
function Convert-SRHybridSettings($j,$Company){
    if($j.modules -isnot [Array] -or $j.mode -isnot [string] -or @($j.modules|Where-Object{$_ -isnot [string]}).Count){throw 'Invalid module selection.'}
    $api=$j.modules -contains 'access_groups'
    $browser=@($j.modules|Where-Object{$_ -ne 'access_groups'}).Count -gt 0
    $tenant='';$label=''
    if($browser){
        if($j.browserConfirm -isnot [bool] -or !$j.browserConfirm){throw 'Confirm the authorized browser target.'}
        $value=([string]$j.tenant).Normalize([Text.NormalizationForm]::FormKC).Trim() -replace '\s+',' '
        if($value.Length -le 350 -and $value -cmatch '\(([A-Za-z0-9_-]{3,100})\)$'){$tenant=$Matches[1];$label=$value}
        elseif($value -cmatch '^[A-Za-z0-9_-]{3,100}$'){$tenant=$value}
        elseif($value.Length -le 180 -and $value -match '(?i)\b(dev|test|demo|sandbox)\b'){$label=$value}
        else{throw 'Enter an exact browser tenant ID or visible DEV/test banner.'}
    }
    if($api){
        if(!$Company -or $j.apiConfirm -isnot [bool] -or !$j.apiConfirm -or $j.apiCompany -cne $Company.id){throw 'Test the API and confirm its authenticated company.'}
        if($browser -and $tenant -cne $Company.id){throw 'API company and browser tenant IDs must match exactly for a mixed run.'}
        $tenant=$Company.id
    }
    # Preserve legacy target and authorization contract for browser modules. API-only must not require browser approval.
    $settings=New-SRRunSettings $j.modules $j.mode $tenant $label $true ($browser -or $api) 'AUTO' $false 0
    $settings.internalApproved=$browser
    if($api){$settings.publicApi=$true;$settings.apiAuthorized=$true;if(!$browser){$settings.target=@{kind='PUBLIC_API_COMPANY';label=($Company.name+' ('+$Company.id+')');confirmed=$true}}}
    return $settings
}
function Invoke-SRHybridBootstrap([string]$SelectorPath){
    $listener=$null;$cred=$null;$company=$null
    try{
        $csrf=[Guid]::NewGuid().ToString('N')+[Guid]::NewGuid().ToString('N')
        $html=[IO.File]::ReadAllText($SelectorPath).Replace('__SR_CSRF__',$csrf)
        $listener=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0);$listener.Start(8)
        $authority='127.0.0.1:'+([Net.IPEndPoint]$listener.LocalEndpoint).Port;$route='/run/'+[Guid]::NewGuid().ToString('N')
        Start-Process -FilePath 'chrome.exe' -ArgumentList @('--new-tab',('http://'+$authority+$route))
        $deadline=[DateTime]::UtcNow.AddMinutes(20)
        while([DateTime]::UtcNow -lt $deadline){
            if(!$listener.Pending()){Start-Sleep -Milliseconds 80;continue}
            $client=$listener.AcceptTcpClient();$stream=$null;$newRun=$null
            try{
                $client.ReceiveTimeout=5000;$client.SendTimeout=5000;$stream=$client.GetStream()
                $req=Read-SRDirectRequest $stream $authority $route 36700160
                if($req.status -ne 200){Send-SRDirectResponse $stream $req.status 'application/json' '{"ok":false,"message":"Invalid local request."}';continue}
                if($req.method -eq 'GET'){Send-SRDirectResponse $stream 200 'text/html' $html;continue}
                $j=ConvertFrom-Json -InputObject $req.body -ErrorAction Stop
                if($j.csrf -cne $csrf){Send-SRDirectResponse $stream 403 'application/json' '{"ok":false,"message":"Session authorization failed."}';continue}
                if($j.action -ceq 'cancel'){Send-SRDirectResponse $stream 200 'application/json' '{"ok":true}';return @{status='CANCELLED'}}
                if($j.action -ceq 'connect'){
                    $cred=$null;$company=$null
                    try{$candidate=New-SRPublicCredential $j;$target=Test-SRPublicConnection $candidate;$cred=$candidate;$company=$target
                        Send-SRDirectResponse $stream 200 'application/json' (ConvertTo-Json -InputObject @{ok=$true;company=$target} -Compress)
                    }catch{Send-SRDirectResponse $stream 400 'application/json' '{"ok":false,"message":"Connection failed. Verify credentials, company_read/configuration_read, Admin role and access group restrictions."}'}
                    continue
                }
                if($j.action -cne 'start'){throw 'Invalid local action.'}
                $root=Join-Path $env:LOCALAPPDATA 'SR_Universal\Runs';[void][IO.Directory]::CreateDirectory($root)
                if($j.resumeId){
                    if($j.resumeId -cnotmatch '^\d{8}_\d{6}_[a-f0-9]{8}$' -or $j.stopped -isnot [bool] -or !$j.stopped){throw 'Enter a valid run ID and confirm previous PAD execution stopped.'}
                    $runDir=Join-Path $root $j.resumeId
                    $p=Join-Path $runDir 'checkpoint.json';$frame=Get-Content -LiteralPath $p -Raw -Encoding UTF8|ConvertFrom-Json
                    if($frame.runId -cne $j.resumeId -or $frame.version -ne '1.3.3' -or $frame.phase -eq 'COMPLETE' -or (Test-Path -LiteralPath (Join-Path $runDir 'retired.flag'))){throw 'This checkpoint cannot be resumed.'}
                    if([IO.Path]::GetFullPath([string]$frame.runDir) -ine [IO.Path]::GetFullPath($runDir)){throw 'Run path differs.'}
                    if($frame.settings.publicApi){if(!$cred -or !$company -or $company.id -cne $frame.settings.tenantId -or !$j.apiConfirm){throw 'Resume requires fresh credentials for the same authenticated company.'}}
                    Set-SRProperty $frame 'workerId' ([Guid]::NewGuid().ToString('N'))
                    if($frame.phase -eq 'EXECUTE'){Set-SRProperty $frame 'resumeConfirmedStop' $true;Enter-SRTenantLock $frame}
                    Reset-SRResumeTrace $frame
                    if($frame.settings.publicApi){Save-SRPublicCredential $frame $cred}
                    Add-SRJournal $runDir @{at=[DateTime]::UtcNow.ToString('o');event='RESUME';cursor=$frame.cursor;reconcile=$frame.reconcile}
                }else{
                    $settings=Convert-SRHybridSettings $j $company
                    if($j.fileName -isnot [string] -or $j.fileName -notmatch '^[^\\/:*?"<>|\x00-\x1f]{1,200}\.(xlsx|xlsm)$' -or $j.workbook -isnot [string] -or $j.workbook.Length -gt 34952536){throw 'Select a valid XLSX/XLSM workbook under 25 MiB.'}
                    $bytes=[Convert]::FromBase64String($j.workbook)
                    if($bytes.Length -lt 4 -or $bytes.Length -gt 26214400 -or $bytes[0] -ne 80 -or $bytes[1] -ne 75){throw 'Workbook format or file size is invalid.'}
                    $runId=[DateTime]::Now.ToString('yyyyMMdd_HHmmss')+'_'+[Guid]::NewGuid().ToString('N').Substring(0,8)
                    $runDir=Join-Path $root $runId;[void][IO.Directory]::CreateDirectory($runDir);$newRun=$runDir
                    $inputPath=Join-Path $runDir ('input-'+$j.fileName);[IO.File]::WriteAllBytes($inputPath,$bytes)
                    # Do not run Excel; existing workbook intelligence processes the selected and dependency sheets.
                    $book=Read-SRWorkbook $inputPath -SkipDocuments -SelectedModules $settings.modules
                    if($settings.modules -contains 'offer_templates'){$book.documents=Get-SRWorkbookDocuments $book}
                    $frame=@{version='1.3.3';runId=$runId;runDir=$runDir;phase='DISCOVER';settings=$settings;workbook=$book;trace=@();cursor=0;reconcile=$false;approvedFingerprint='';startedAt=[DateTime]::UtcNow.ToString('o')}
                    if($settings.publicApi){Save-SRPublicCredential $frame $cred}
                    Save-SRCheckpoint $frame
                    Add-SRJournal $runDir @{at=[DateTime]::UtcNow.ToString('o');event='RUN_STARTED';workbookHash=$book.fingerprint;settings=$settings}
                    $newRun=$null
                }
                Send-SRDirectResponse $stream 200 'application/json' '{"ok":true}'
                return @{status='READY';runDir=$frame.runDir;apiOnly=($frame.settings.publicApi -eq $true -and @($frame.settings.modules).Count -eq 1);plannerUrl=('http://'+$authority+$route);targetUrl=(Get-SRPublicTargetUrl $frame.settings);frameB64=(ConvertTo-SRB64 (Get-SRCompact $frame))}
            }catch{
                if($newRun){Remove-Item -LiteralPath $newRun -Recurse -Force -ErrorAction SilentlyContinue}
                if($stream){try{Send-SRDirectResponse $stream 400 'application/json' '{"ok":false,"message":"Request could not be prepared. Check workbook, target, module selection and previous run status; no new vendor write was initiated."}'}catch{}}
            }finally{if($stream){$stream.Dispose()};$client.Close()}
        }
        return @{status='CANCELLED';message='Local selection expired.'}
    }finally{if($listener){$listener.Stop()};$cred=$null;$company=$null}
}
