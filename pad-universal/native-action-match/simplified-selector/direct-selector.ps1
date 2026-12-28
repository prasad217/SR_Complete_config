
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
$oldPath=$script:SRSelectorPath;$script:SRSelectorPath=$null
try{$s=Show-SRSettings $Book;if($s.modules -contains 'access_groups' -and !$s.tenantId){throw 'Access Groups require the tenant ID.'};return $s}finally{$script:SRSelectorPath=$oldPath}
}
}
