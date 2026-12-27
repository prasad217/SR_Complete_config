# Native single-Main adapter for SR Universal 1.3.3. Windows PowerShell 5.1.
$ErrorActionPreference='Stop'
$script:NFRoot=$PSScriptRoot
$script:NFHashes=@{
 'windows.ps1'='2d240269f42e94dd30b39b82f2002300fa08fc1757b617b91125dbc465ff93af'
 'LibraryLookupEngine.js'='49e4b4c5d729b63f3b5f46b16df61392111f202bbf11b44504bd234ae3c49c9d'
 'DispatchRequest.js'='6c1683d482a57007975bc41015de623540726a04a1ff03b5506f4474d3fdcd29'
 'operation-selector.html'='214b4fcf22a0a8e8e94ffcb125ad15bf6ddb510d6a044962cef4d2bfa4631a14'
 'dashboard.html'='bed121d1d2397d2f9c77e38fc782d8af454148a1528795d988c64ad2c8d9f757'
}
function Get-NFVerifiedPath([string]$Name){
 if(!$script:NFHashes.ContainsKey($Name)){throw 'Unknown native runtime file.'}
 $p=Join-Path $script:NFRoot $Name
 if(!(Test-Path -LiteralPath $p -PathType Leaf)){throw ('Missing runtime file: '+$p)}
 if((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant() -ne $script:NFHashes[$Name]){throw ('Runtime SHA-256 mismatch: '+$Name)}
 return $p
}
. (Get-NFVerifiedPath 'windows.ps1')
function Assert-NFPacket([string]$Packet){
 if($Packet -notmatch '\A[A-Za-z0-9+/]+={0,2}\z'){throw 'Empty or invalid Base64 packet. Stop; do not retry a pending save.'}
 [void][Convert]::FromBase64String($Packet)
}
function Get-NFTerminal([string]$Status,[string]$RunDir,[string]$Message){
 if(!$Message){$Message=switch($Status){'COMPLETE'{'Run complete. Check reports for each record outcome.'};'CANCELLED'{'Run cancelled.'};default{'Run stopped. Inspect the checkpoint and report before resuming.'}}}
 return @{status=$Status;runDir=$RunDir;message=$Message;targetUrl='';stateB64='';script=''}
}
function Get-NFReady($State){
 Assert-NFPacket $State.frameB64
 if($State.mode -eq 'ENGINE'){
  $js=[IO.File]::ReadAllText((Get-NFVerifiedPath 'LibraryLookupEngine.js'),[Text.Encoding]::UTF8)
  $js=$js.Replace('__SR_FRAME_PACKET__',$State.frameB64)
 }elseif($State.mode -eq 'DISPATCH'){
  Assert-NFPacket $State.requestB64
  $f=ConvertFrom-SRB64 $State.frameB64
  if($f.phase -eq 'EXECUTE'){Enter-SRTenantLock $f}
  $js=[IO.File]::ReadAllText((Get-NFVerifiedPath 'DispatchRequest.js'),[Text.Encoding]::UTF8)
  $js=$js.Replace('__SR_FRAME_PACKET__',$State.frameB64).Replace('__SR_REQUEST_PACKET__',$State.requestB64)
  $prefix='function ExecuteScript() {'
  if(!$js.StartsWith($prefix,[StringComparison]::Ordinal)){throw 'Unexpected dispatcher entry point.'}
  $js='function SRNativeInner() {'+$js.Substring($prefix.Length)
  $js="function ExecuteScript() {`n"+$js+"`nreturn btoa(unescape(encodeURIComponent(SRNativeInner())));`n}"
 }else{throw 'Unknown native transport mode.'}
 return @{status='READY';stateB64=(ConvertTo-SRB64 $State);script=$js;runDir=$State.runDir;targetUrl=$State.targetUrl;message=''}
}
function Invoke-NFStart {
 $runDir=''
 try{
  foreach($file in $script:NFHashes.Keys){[void](Get-NFVerifiedPath $file)}
  $script:SRSelectorPath=Get-NFVerifiedPath 'operation-selector.html'
  $result=Invoke-SRBootstrap
  $runDir=[string]$result.runDir
  if($result.status -eq 'CANCELLED'){return (Get-NFTerminal 'CANCELLED' $runDir '')}
  if($result.status -ne 'READY'){throw ('Unexpected bootstrap status: '+$result.status)}
  return (Get-NFReady @{mode='ENGINE';frameB64=$result.frameB64;requestB64='';pollCount=0;startedAt='';runDir=$runDir;targetUrl=$result.targetUrl})
 }catch [OperationCanceledException]{return (Get-NFTerminal 'CANCELLED' $runDir '')}
 catch{return (Get-NFTerminal 'HALTED' $runDir $_.Exception.Message)}
}
function Invoke-NFStep([string]$StateB64,[string]$BrowserResultB64){
 $dir=''
 try{
  Assert-NFPacket $StateB64
  $s=ConvertFrom-SRB64 $StateB64
  $dir=[string]$s.runDir
  Assert-NFPacket $BrowserResultB64
  if($s.mode -eq 'ENGINE'){
   $r=Invoke-SRProcessTick $BrowserResultB64 (Get-NFVerifiedPath 'dashboard.html')
  }elseif($s.mode -eq 'DISPATCH'){
   $poll=ConvertFrom-SRB64 $BrowserResultB64
   if($poll.pending -isnot [bool]){throw 'Invalid dispatcher result.'}
   Assert-NFPacket $poll.responseB64
   if($poll.pending){
    $s.pollCount=[int]$s.pollCount+1
    if($s.pollCount -lt 160 -and ([DateTime]::UtcNow-(ConvertTo-SRUtc $s.startedAt)).TotalSeconds -lt 60){return (Get-NFReady $s)}
    # Mark uncertain, do not redispatch or synthesize a success.
    $poll.responseB64=ConvertTo-SRB64 @{status=0;body=@{message='Bounded native transport poll expired. Reconcile any write.'}}
   }
   $r=Invoke-SRCompleteRequest $s.frameB64 $poll.responseB64
  }else{throw 'Unknown native transport mode.'}
  switch($r.status){
   'CONTINUE' {$s.mode='ENGINE';$s.frameB64=$r.frameB64;$s.requestB64='';$s.pollCount=0;$s.startedAt='';return (Get-NFReady $s)}
   'REQUEST' {$s.mode='DISPATCH';$s.frameB64=$r.frameB64;$s.requestB64=$r.requestB64;$s.pollCount=0;$s.startedAt=[DateTime]::UtcNow.ToString('o');return (Get-NFReady $s)}
   'COMPLETE' {return (Get-NFTerminal 'COMPLETE' $dir $r.message)}
   'CANCELLED' {return (Get-NFTerminal 'CANCELLED' $dir $r.message)}
   'HALTED' {return (Get-NFTerminal 'HALTED' $dir $r.message)}
   default {throw ('Unknown engine status: '+$r.status)}
  }
 }catch{return (Get-NFTerminal 'HALTED' $dir $_.Exception.Message)}
}
