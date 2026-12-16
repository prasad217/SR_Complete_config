param([string]$OutputDirectory=(Join-Path ([IO.Path]::GetTempPath()) 'SR-Workbook-Fixtures'))
$ErrorActionPreference='Stop'
$ProjectRoot=Split-Path $PSScriptRoot -Parent
. (Join-Path $ProjectRoot 'src/windows.ps1')
[void][IO.Directory]::CreateDirectory($OutputDirectory)
$results=@()
foreach($file in Get-ChildItem (Join-Path $ProjectRoot 'templates') -Filter '*.xlsx'){
 $book=Read-SRWorkbook $file.FullName
 Write-SRAtomic (Join-Path $OutputDirectory ($file.BaseName+'.raw.json')) (ConvertTo-Json -InputObject $book -Depth 100 -Compress)
 $results+=@{workbook=$file.Name;sha256=$book.fingerprint;parseMilliseconds=$book.parseMilliseconds;status='PARSED'}
}
$results|ConvertTo-Json -Depth 10|Set-Content (Join-Path $ProjectRoot 'results/powershell-workbooks.json') -Encoding UTF8
