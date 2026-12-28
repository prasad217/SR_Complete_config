# Embedded original selection webpage (gzip-compressed HTML asset, no executable PowerShell payload).
function Get-SRDirectWebPage([string]$Path) {
    $bytes=[Convert]::FromBase64String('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')
    $mem=[IO.MemoryStream]::new($bytes,$false)
    $zip=[IO.Compression.GZipStream]::new($mem,[IO.Compression.CompressionMode]::Decompress)
    $reader=[IO.StreamReader]::new($zip,[Text.Encoding]::UTF8)
    try{$html=$reader.ReadToEnd();if($html.Length -gt 32768){throw 'Embedded selection page exceeds limit.'};return $html}finally{$reader.Dispose();$mem.Dispose()}
}
function Read-SRDirectRequest($Stream,[string]$Authority,[string]$Route) {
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
    return New-SRRunSettings $j.modules $j.mode $tenant $label $true $true 'AUTO' $false 0
}
function Show-SRDirectSettings($Book) {
    $listener=$null;$fallback=$false
    try {
        $html=Get-SRDirectWebPage $script:SRSelectorPath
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
        $oldPath=$script:SRSelectorPath;$script:SRSelectorPath=$null
        try{return Show-SRSettings $Book}finally{$script:SRSelectorPath=$oldPath}
    }
}
