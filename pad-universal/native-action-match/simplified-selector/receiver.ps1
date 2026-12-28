function Read-SRDirectRequest($Stream,[string]$Authority,[string]$Route) {
    # Bounded HTTP/1.x parser; never follows arbitrary paths or accepts other origins.
    $watch=[Diagnostics.Stopwatch]::StartNew()
    $head=New-Object 'Collections.Generic.List[byte]'
    while($head.Count -lt 12288){
        if($watch.Elapsed.TotalSeconds -gt 5){throw 'Request deadline exceeded.'}
        $n=$Stream.ReadByte();if($n -lt 0){throw 'Incomplete request.'};$head.Add([byte]$n)
        $i=$head.Count
        if($i -ge 4 -and $head[$i-4] -eq 13 -and $head[$i-3] -eq 10 -and $head[$i-2] -eq 13 -and $head[$i-1] -eq 10){break}
    }
    if($head.Count -ge 12288){throw 'Request headers too large.'}
    $lines=[Text.Encoding]::ASCII.GetString($head.ToArray()) -split "\r\n"
    if($lines[0] -cnotmatch '^(GET|POST) ([^ ]+) HTTP/1\.[01]$'){throw 'Invalid request line.'}
    $method=$Matches[1];$path=$Matches[2];$headers=@{}
    foreach($line in $lines|Select-Object -Skip 1){
        if(!$line){continue};$at=$line.IndexOf(':');if($at -lt 1){throw 'Invalid request header.'}
        $key=$line.Substring(0,$at).Trim().ToLowerInvariant();if($headers.ContainsKey($key)){throw 'Duplicate request header.'};$headers[$key]=$line.Substring($at+1).Trim()
    }
    if($headers['host'] -cne $Authority -or $path -cne $Route){return @{status=404}}
    if($method -eq 'GET'){return @{status=200;method='GET'}}
    if($headers['origin'] -cne ('http://'+$Authority) -or $headers.ContainsKey('transfer-encoding') -or $headers['content-type'] -cne 'application/json'){return @{status=403}}
    $length=0
    if(![int]::TryParse([string]$headers['content-length'],[ref]$length) -or $length -lt 1 -or $length -gt 16384){return @{status=400}}
    $body=New-Object byte[] $length;$offset=0
    while($offset -lt $length){if($watch.Elapsed.TotalSeconds -gt 5){throw 'Request deadline exceeded.'};$n=$Stream.Read($body,$offset,$length-$offset);if($n -le 0){throw 'Incomplete request body.'};$offset+=$n}
    return @{status=200;method='POST';body=([Text.UTF8Encoding]::new($false,$true).GetString($body))}
}
function Send-SRDirectResponse($Stream,[int]$Status,[string]$Type,[string]$Body) {
    $bytes=[Text.Encoding]::UTF8.GetBytes($Body)
    $reason=switch($Status){200{'OK'} 400{'Bad Request'} 403{'Forbidden'} 404{'Not Found'} default{'Error'}}
    $headers="HTTP/1.1 $Status $reason`r`nContent-Type: $Type; charset=utf-8`r`nContent-Length: $($bytes.Length)`r`nConnection: close`r`nCache-Control: no-store`r`nReferrer-Policy: no-referrer`r`nX-Content-Type-Options: nosniff`r`nContent-Security-Policy: default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'`r`n`r`n"
    $h=[Text.Encoding]::ASCII.GetBytes($headers);$Stream.Write($h,0,$h.Length);$Stream.Write($bytes,0,$bytes.Length);$Stream.Flush()
}
function Convert-SRDirectSelection([string]$Body) {
    $j=ConvertFrom-Json -InputObject $Body -ErrorAction Stop
    if($j.schema -cne 'SR_SIMPLE_SELECTION_V2' -or $j.modules -isnot [Array] -or $j.mode -isnot [string] -or $j.tenant -isnot [string] -or $j.intent -cne 'AUTHORIZED_TARGET_AND_INTEGRATION'){throw 'Invalid operation selection.'}
    if(@($j.modules|Where-Object{$_ -isnot [string]}).Count){throw 'Invalid module identifiers.'}
    $value=$j.tenant.Normalize([Text.NormalizationForm]::FormKC).Trim() -replace '\s+',' '
    $tenant='';$label=''
    if($value.Length -le 350 -and $value -cmatch '\(([A-Za-z0-9_-]{3,100})\)$'){$tenant=$Matches[1];$label=$value}
    elseif($value -cmatch '^[A-Za-z0-9_-]{3,100}$'){$tenant=$value}
    elseif($value.Length -le 180 -and $value -match '(?i)\b(dev|test|demo|sandbox)\b'){$label=$value}
    else{throw 'Enter the tenant ID or exact visible tenant banner.'}
    # The visible OK action confirms authorization; the separate plan-approval gate is unchanged.
    # The existing validator and runtime still enforce real tenant guard and write constraints.
    if($j.modules -contains 'access_groups' -and !$tenant){throw 'Access Groups require the tenant ID.'}
    return New-SRRunSettings $j.modules $j.mode $tenant $label $true $true 'AUTO' $false 0
}
function Show-SRDirectSettings($Book) {
    $listener=$null;$fallback=$false
    try {
        $html=(Get-SRDirectWebPage $script:SRSelectorPath).Replace('__AUTO__','%DetectedBanner%')
        $listener=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
        $listener.Start(8);$port=([Net.IPEndPoint]$listener.LocalEndpoint).Port
        $authority='127.0.0.1:'+$port;$route='/run/'+[Guid]::NewGuid().ToString('N')
        Start-Process ('http://'+$authority+$route)
        $deadline=[DateTime]::UtcNow.AddMinutes(15)
        while([DateTime]::UtcNow -lt $deadline){
            if(!$listener.Pending()){Start-Sleep -Milliseconds 100;continue}
            $client=$listener.AcceptTcpClient();$stream=$null
            try {
                $client.ReceiveTimeout=1500;$client.SendTimeout=1500;$stream=$client.GetStream()
                $request=Read-SRDirectRequest $stream $authority $route
                if($request.status -ne 200){Send-SRDirectResponse $stream $request.status 'application/json' '{"ok":false,"message":"Invalid local request."}';continue}
                if($request.method -eq 'GET'){Send-SRDirectResponse $stream 200 'text/html' $html;continue}
                try{
                    $obj=ConvertFrom-Json -InputObject $request.body -ErrorAction Stop
                    if($obj.cancel -is [bool] -and $obj.cancel){Send-SRDirectResponse $stream 200 'application/json' '{"ok":true}';return $null}
                    $settings=Convert-SRDirectSelection $request.body
                }catch{
                    $message=ConvertTo-Json -InputObject @{ok=$false;message=$_.Exception.Message} -Compress
                    Send-SRDirectResponse $stream 400 'application/json' $message;continue
                }
                Send-SRDirectResponse $stream 200 'application/json' '{"ok":true}'
                return $settings
            }catch{
                if($stream){try{Send-SRDirectResponse $stream 400 'application/json' '{"ok":false,"message":"Incomplete or invalid request."}'}catch{}}
            }finally{if($stream){$stream.Dispose()};$client.Close()}
        }
        return $null
    }catch{$fallback=$true}finally{if($listener){$listener.Stop()}}
    if($fallback){
        # If corporate browser/network policy disallows loopback, use the existing
        # native form directly, NOT the legacy browser/download picker.
        $oldPath=$script:SRSelectorPath;$script:SRSelectorPath=$null
        try{$s=Show-SRSettings $Book;if($s.modules -contains 'access_groups' -and !$s.tenantId){throw 'Access Groups require the tenant ID.'};return $s}finally{$script:SRSelectorPath=$oldPath}
    }
}
