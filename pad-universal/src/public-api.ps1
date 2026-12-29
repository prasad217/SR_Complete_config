# Public API adapter for the existing PAD checkpoint dispatcher. No credentials in browser or PAD output.
function New-SRPublicCredential($InputObject) {
    if($InputObject.authMode -ceq 'oauth'){
        if($InputObject.clientId -isnot [string] -or $InputObject.clientSecret -isnot [string] -or !$InputObject.clientId.Trim() -or !$InputObject.clientSecret.Trim() -or $InputObject.clientId.Length -gt 1024 -or $InputObject.clientSecret.Length -gt 4096){throw 'Enter OAuth client ID and client secret.'}
        return @{mode='oauth';clientId=$InputObject.clientId;secret=$InputObject.clientSecret;token='';tokenExpiry='';expires=[DateTime]::UtcNow.AddHours(4).ToString('o')}
    }
    if($InputObject.authMode -ceq 'key'){
        if($InputObject.apiKey -isnot [string] -or $InputObject.apiKey.Length -lt 16 -or $InputObject.apiKey.Length -gt 1024 -or $InputObject.apiKey -match '[\x00-\x20\x7f]'){throw 'Enter a valid API key.'}
        return @{mode='key';secret=$InputObject.apiKey;expires=[DateTime]::UtcNow.AddHours(4).ToString('o')}
    }
    throw 'Choose OAuth or API key.'
}
function Invoke-SRPublicHttp([string]$Method,[string]$Path,$Headers,$Body,[string]$ContentType='application/json'){
    # Only documented paths on the fixed HTTPS origin. Redirects are forbidden.
    if($Method -notin @('GET','POST','PUT') -or $Path -notmatch '^/(identity/oauth/token|configuration/(company|access-groups(?:/[A-Za-z0-9_.~-]+)?|job-properties(?:/[A-Za-z0-9_.~-]+/values)?))(?:\?pageSize=\d{1,4}(?:&pageId=[A-Za-z0-9_.~%+-]{1,6144})?)?$'){throw 'Public API route is not allowlisted.'}
    if($Path -eq '/identity/oauth/token' -and $Method -ne 'POST'){throw 'Invalid token request.'}
    if($Method -ne 'GET' -and $Path -ne '/identity/oauth/token' -and !(($Method -eq 'POST' -and $Path -ceq '/configuration/access-groups') -or ($Method -eq 'PUT' -and $Path -cmatch '^/configuration/access-groups/[A-Za-z0-9_.~-]+$'))){throw 'Public write route is not allowlisted.'}
    if($Path -match '/\.\.?(/|\?|$)'){throw 'Invalid API path segment.'}
    $args=@{Uri=('https://api.smartrecruiters.com'+$Path);Method=$Method;Headers=$Headers;UseBasicParsing=$true;TimeoutSec=30;MaximumRedirection=0;ErrorAction='Stop'}
    if($null -ne $Body){$args.Body=$Body;$args.ContentType=$ContentType}
    try{
        [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
        $res=Invoke-WebRequest @args
        if($res.RawContentLength -gt 33554432){return @{status=0;body=@{message='Response exceeded safety limit.'}}}
        $data=if($res.Content){ConvertFrom-Json -InputObject $res.Content -ErrorAction Stop}else{$null}
        return @{status=[int]$res.StatusCode;body=$data}
    }catch{
        $status=0;$retry=0
        try{if($_.Exception.Response){$status=[int]$_.Exception.Response.StatusCode;$rawRetry=$_.Exception.Response.Headers['Retry-After'];if(![int]::TryParse([string]$rawRetry,[ref]$retry)){$until=[DateTimeOffset]::MinValue;if([DateTimeOffset]::TryParse([string]$rawRetry,[ref]$until)){$retry=[int][Math]::Ceiling(($until-[DateTimeOffset]::UtcNow).TotalSeconds)}}}}catch{}
        # No vendor error body, original exception or request headers may leave this function.
        return @{status=$status;body=@{message=if($status){'SmartRecruiters returned HTTP '+$status}else{'Public API network or response uncertainty.'}};retryAfter=[Math]::Max(0,$retry)}
    }
}
function Get-SRPublicHeaders($Credential,[switch]$Refresh){
    if((ConvertTo-SRUtc $Credential.expires) -le [DateTime]::UtcNow){throw 'Authentication expired. Resume and authenticate again.'}
    if($Credential.mode -eq 'key'){return @{'X-SmartToken'=$Credential.secret;Accept='application/json'}}
    if($Credential.mode -ne 'oauth'){throw 'Invalid authentication mode.'}
    if($Refresh -or !$Credential.token -or !$Credential.tokenExpiry -or (ConvertTo-SRUtc $Credential.tokenExpiry) -le [DateTime]::UtcNow.AddSeconds(30)){
        $form='grant_type=client_credentials&client_id='+[Uri]::EscapeDataString($Credential.clientId)+'&client_secret='+[Uri]::EscapeDataString($Credential.secret)
        $token=Invoke-SRPublicHttp 'POST' '/identity/oauth/token' @{Accept='application/json'} $form 'application/x-www-form-urlencoded'
        if($token.status -ne 200 -or !$token.body.access_token -or $token.body.token_type -ine 'bearer' -or [int]$token.body.expires_in -lt 1){throw 'OAuth authentication failed or token response invalid.'}
        Set-SRProperty $Credential 'token' ([string]$token.body.access_token)
        Set-SRProperty $Credential 'tokenExpiry' ([DateTime]::UtcNow.AddSeconds([Math]::Min(86400,[int]$token.body.expires_in)).ToString('o'))
    }
    return @{Authorization=('Bearer '+$Credential.token);Accept='application/json'}
}
function Invoke-SRPublicRequest($Credential,[string]$Method,[string]$Path,$Body){
    $refreshed=$false
    for($i=0;$i -lt 3;$i++){
        $headers=Get-SRPublicHeaders $Credential
        $json=if($null -ne $Body){ConvertTo-Json -InputObject $Body -Depth 100 -Compress}else{$null}
        $r=Invoke-SRPublicHttp $Method $Path $headers $json
        if($Method -ne 'GET'){return $r} # Never retry writes, even 401/429.
        if($r.status -eq 401 -and $Credential.mode -eq 'oauth' -and !$refreshed){$null=Get-SRPublicHeaders $Credential -Refresh;$refreshed=$true;continue}
        if(($r.status -eq 429 -or $r.status -ge 500) -and $i -lt 2){$wait=if($r.retryAfter){[int]$r.retryAfter}else{[Math]::Pow(2,$i)};if($wait -gt 30){return $r};Start-Sleep -Seconds $wait;continue}
        return $r
    }
    return $r
}
function Test-SRPublicConnection($Credential){
    $c=Invoke-SRPublicRequest $Credential 'GET' '/configuration/company' $null
    if($c.status -ne 200 -or !$c.body.identifier -or !$c.body.name){throw 'Company identity could not be verified. Check company_read/configuration_read and role.'}
    $g=Invoke-SRPublicRequest $Credential 'GET' '/configuration/access-groups?pageSize=1' $null
    if($g.status -ne 200 -or $null -eq $g.body.PSObject.Properties['content']){throw 'Access Group read permission could not be verified. Check configuration_read, Admin role and access restrictions.'}
    return @{id=[string]$c.body.identifier;name=[string]$c.body.name;readVerified=$true}
}
function Get-SRPublicCredentialPath([string]$RunDir){return Join-Path $RunDir 'api-session.dpapi'}
function Save-SRPublicCredential($Frame,$Credential){
    Add-Type -AssemblyName System.Security
    $data=[Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -InputObject $Credential -Depth 6 -Compress))
    $entropy=[Text.Encoding]::UTF8.GetBytes('SR_PUBLIC_SESSION_V1|'+$Frame.runId+'|'+$Frame.settings.tenantId)
    try{
        $encrypted=[Security.Cryptography.ProtectedData]::Protect($data,$entropy,[Security.Cryptography.DataProtectionScope]::CurrentUser)
        Write-SRAtomic (Get-SRPublicCredentialPath $Frame.runDir) ([Convert]::ToBase64String($encrypted))
    }finally{[Array]::Clear($data,0,$data.Length)}
}
function Read-SRPublicCredential($Frame){
    Add-Type -AssemblyName System.Security
    $p=Get-SRPublicCredentialPath $Frame.runDir
    if(!(Test-Path -LiteralPath $p -PathType Leaf)){throw 'API session unavailable. Resume and authenticate again.'}
    $entropy=[Text.Encoding]::UTF8.GetBytes('SR_PUBLIC_SESSION_V1|'+$Frame.runId+'|'+$Frame.settings.tenantId)
    try{
        $data=[Security.Cryptography.ProtectedData]::Unprotect([Convert]::FromBase64String([IO.File]::ReadAllText($p)),$entropy,[Security.Cryptography.DataProtectionScope]::CurrentUser)
        $c=ConvertFrom-Json -InputObject ([Text.Encoding]::UTF8.GetString($data))
        if((ConvertTo-SRUtc $c.expires) -le [DateTime]::UtcNow){throw 'Expired'}
        return $c
    }catch{throw 'API session could not be decrypted or has expired. Resume and authenticate again.'}
    finally{if($data){[Array]::Clear($data,0,$data.Length)}}
}
function Remove-SRPublicCredential($Frame){if($Frame.settings.publicApi){$p=Get-SRPublicCredentialPath $Frame.runDir;Remove-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue}}
function Invoke-SRPublicPending($Frame,$Request){
    # The checkpoint has already recorded this request and any WRITE_INTENT.
    if(!$Frame.settings.publicApi -or !$Frame.settings.apiAuthorized -or $Frame.settings.modules -notcontains 'access_groups' -or $Request.transport -cne 'public' -or $Request.tenantId -cne $Frame.settings.tenantId){return @{status=403;body=@{message='Public route not authorized.'}}}
    try{
        $credential=Read-SRPublicCredential $Frame
        if($Request.write){
            $full=Expand-SRContext $Frame
            if($full.phase -ne 'EXECUTE' -or $full.settings.mode -notin @('Create','Update') -or !$full.approvedFingerprint -or $full.approvedFingerprint -cne $full.plan.fingerprint){return @{status=403;body=@{message='Approved plan missing.'}}}
            $op=@($full.plan.ops)[$full.cursor]
            $method=if($op.operation -eq 'CREATE'){'POST'}else{'PUT'}
            $path='/configuration/access-groups'+$(if($method -eq 'PUT'){'/'+[Uri]::EscapeDataString($op.baseline.id)}else{''})
            if($op.module -ne 'access_groups' -or $op.status -ne 'READY' -or $op.verificationContract -ne 'PUBLIC_INDEPENDENT_DETAIL' -or $Request.method -cne $method -or $Request.path -cne $path -or (ConvertTo-Json $Request.body -Depth 100 -Compress) -cne (ConvertTo-Json $op.expected -Depth 100 -Compress)){return @{status=403;body=@{message='Write differs from approved public plan.'}}}
            $company=Invoke-SRPublicRequest $credential 'GET' '/configuration/company' $null
            if($company.status -ne 200 -or $company.body.identifier -cne $Frame.settings.tenantId){return @{status=403;body=@{message='Authenticated company mismatch.'}}}
        }elseif($Request.method -cne 'GET'){return @{status=403;body=@{message='Read-only public route.'}}}
        $res=Invoke-SRPublicRequest $credential $Request.method $Request.path $Request.body
        Save-SRPublicCredential $Frame $credential
        return $res
    }catch{return @{status=0;body=@{message='Public API authentication or transport unavailable. Resume with fresh credentials; uncertain writes are not repeated.'}}}
}
