# Windows-only mock authentication and transport contract tests. No vendor HTTP calls.
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../src/windows.ps1')
. (Join-Path $PSScriptRoot '../src/public-api.ps1')
. (Join-Path $PSScriptRoot '../src/public-bootstrap.ps1')
$script:calls=New-Object Collections.Generic.List[object]
$script:scenario='ok';$script:getCount=0
function Assert($Condition,[string]$Message){if(!$Condition){throw $Message}}
# Replace network function in process; all credentials are fictional.
function Invoke-SRPublicHttp([string]$Method,[string]$Path,$Headers,$Body,[string]$ContentType='application/json'){
    $script:calls.Add(@{method=$Method;path=$Path;headers=$Headers;body=$Body})
    if($Path -eq '/identity/oauth/token'){if($script:scenario -eq 'invalid'){return @{status=401;body=@{}}};return @{status=200;body=@{access_token='mock-token';token_type='bearer';expires_in=1800}}}
    if($Method -eq 'POST'){return @{status=429;body=@{};retryAfter=1}}
    if($script:scenario -eq 'refresh'){$script:getCount++;if($script:getCount -eq 1){return @{status=401;body=@{}}}}
    if($Path -eq '/configuration/company'){return @{status=200;body=[pscustomobject]@{identifier='sandbox';name='Sandbox'}}}
    return @{status=200;body=[pscustomobject]@{content=@();nextPageId=$null}}
}
$oauth=New-SRPublicCredential ([pscustomobject]@{authMode='oauth';clientId='mock-client';clientSecret='mock-secret'})
$c=Test-SRPublicConnection $oauth
Assert ($c.id -eq 'sandbox') 'Company identity mismatch'
Assert ($script:calls[0].body -match 'grant_type=client_credentials') 'Incorrect grant'
Assert ($script:calls[1].headers.Authorization -eq 'Bearer mock-token') 'Incorrect OAuth header'
$key=New-SRPublicCredential ([pscustomobject]@{authMode='key';apiKey='fictional_1234567890123456789012'})
Assert ((Get-SRPublicHeaders $key)['X-SmartToken'] -eq $key.secret) 'Incorrect API key header'
$script:scenario='refresh';$script:getCount=0;$before=$script:calls.Count
$r=Invoke-SRPublicRequest $oauth 'GET' '/configuration/company' $null
Assert ($r.status -eq 200 -and $script:calls.Count-$before -eq 3) 'Safe 401 refresh failed'
$before=$script:calls.Count;$r=Invoke-SRPublicRequest $oauth 'POST' '/configuration/access-groups' @{name='mock'}
Assert ($r.status -eq 429 -and $script:calls.Count-$before -eq 1) 'Write retry was not blocked'
$script:scenario='invalid';$fresh=New-SRPublicCredential ([pscustomobject]@{authMode='oauth';clientId='mock';clientSecret='mock'})
$failed=$false;try{$null=Get-SRPublicHeaders $fresh}catch{$failed=$true};Assert $failed 'Invalid token response accepted'
Assert ((Test-SRSelectedWorksheet 'Screening Questions' @('question_sets')) -eq $true) 'Master dependency omitted'
Assert ((Test-SRSelectedWorksheet 'Access Groups' @('question_sets')) -eq $false) 'Unselected group worksheet loaded'
Assert ((Test-SRSelectedWorksheet 'JobOrg Values' @('access_groups')) -eq $true) 'Reference dependency omitted'
$settings=Convert-SRHybridSettings ([pscustomobject]@{modules=@('access_groups');mode='Create';apiConfirm=$true;apiCompany='sandbox'}) $c
Assert ($settings.publicApi -and !$settings.internalApproved) 'API-only incorrectly requires browser'
$failed=$false;try{$null=Convert-SRHybridSettings ([pscustomobject]@{modules=@('access_groups','question_sets');mode='Create';apiConfirm=$true;apiCompany='sandbox';browserConfirm=$true;tenant='other'}) $c}catch{$failed=$true};Assert $failed 'Mixed wrong tenant accepted'
# DPAPI round-trip in temp directory; no plaintext secrets persisted.
$temp=Join-Path ([IO.Path]::GetTempPath()) ('sr-api-'+[Guid]::NewGuid().ToString('N'));[void][IO.Directory]::CreateDirectory($temp)
try{
 $frame=@{settings=$settings;runId='mock-run';runDir=$temp}
 Save-SRPublicCredential $frame $key
 $encrypted=[IO.File]::ReadAllText((Get-SRPublicCredentialPath $temp))
 Assert (!$encrypted.Contains($key.secret)) 'Plaintext key persisted'
 Assert ((Read-SRPublicCredential $frame).secret -eq $key.secret) 'DPAPI round-trip failed'
 $other=@{settings=@{tenantId='other'};runId='mock-run';runDir=$temp};$failed=$false;try{$null=Read-SRPublicCredential $other}catch{$failed=$true};Assert $failed 'Cross-tenant credential decryption accepted'
 Remove-SRPublicCredential $frame;Assert (!(Test-Path (Get-SRPublicCredentialPath $temp))) 'Credential cleanup failed'
}finally{Remove-Item -LiteralPath $temp -Recurse -Force}
Write-Output 'PUBLIC API MOCK AUTH/DPAPI/WORKSHEET CHECKS PASSED'
