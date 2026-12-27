# Copies the supplied, hashed local runtime only. No downloads, admin rights, policy changes, or tenant access.
$ErrorActionPreference='Stop'
$src=Join-Path $PSScriptRoot 'runtime'
$target=Join-Path $env:LOCALAPPDATA 'SR_Universal\Runtime\v1.3.3'
$manifest=Get-Content -LiteralPath (Join-Path $src 'SHA256SUMS.json') -Raw -Encoding UTF8|ConvertFrom-Json
$names=@('windows.ps1','dashboard.html','operation-selector.html','LibraryLookupEngine.js','DispatchRequest.js')
if(@($manifest.PSObject.Properties).Count -ne $names.Count){throw 'Unexpected runtime manifest entries.'}
foreach($name in $names){
 $expect=[string]$manifest.$name
 if($expect -notmatch '^[a-f0-9]{64}$'){throw ('Missing valid hash: '+$name)}
 $from=Join-Path $src $name;$to=Join-Path $target $name
 if((Get-FileHash -LiteralPath $from -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expect){throw ('Damaged source file: '+$name)}
 if((Test-Path -LiteralPath $to) -and (Get-FileHash -LiteralPath $to -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expect){throw ('Different runtime file already exists: '+$to+'. Do not overwrite an unreviewed copy.')}
}
[void][IO.Directory]::CreateDirectory($target)
foreach($name in $names){
 $from=Join-Path $src $name;$to=Join-Path $target $name
 if(!(Test-Path -LiteralPath $to)){Copy-Item -LiteralPath $from -Destination $to}
 if((Get-FileHash -LiteralPath $to -Algorithm SHA256).Hash.ToLowerInvariant() -ne [string]$manifest.$name){throw ('Runtime copy verification failed: '+$name)}
}
Write-Output ('Verified 5 runtime files at '+$target)
