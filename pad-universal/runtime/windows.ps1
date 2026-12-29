# Shared Windows PowerShell 5.1 functions. No Python, Node, hosted service or AI runtime.
$ErrorActionPreference = 'Stop'
function ConvertTo-SRB64($Value) { [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -InputObject $Value -Depth 100 -Compress))) }
function ConvertFrom-SRB64([string]$Value) { [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($Value)) | ConvertFrom-Json }
function ConvertTo-SRUtc($Value){if($Value -is [DateTime]){return $Value.ToUniversalTime()};if($Value -is [DateTimeOffset]){return $Value.UtcDateTime};return [DateTimeOffset]::Parse([string]$Value,[Globalization.CultureInfo]::InvariantCulture,[Globalization.DateTimeStyles]::AssumeUniversal).UtcDateTime}
function Write-SRAtomic([string]$Path,[string]$Text) {
    $temp=$Path+'.'+[Guid]::NewGuid().ToString('N')+'.tmp'
    try { [IO.File]::WriteAllText($temp,$Text,(New-Object Text.UTF8Encoding($false))); if([IO.File]::Exists($Path)){[IO.File]::Replace($temp,$Path,[System.Management.Automation.Language.NullString]::Value)}else{[IO.File]::Move($temp,$Path)} }
    finally { if([IO.File]::Exists($temp)){[IO.File]::Delete($temp)} }
}
function Add-SRJournal([string]$Directory,$Event) {
    $line=(ConvertTo-Json -InputObject $Event -Depth 100 -Compress)+[Environment]::NewLine
    $bytes=[Text.Encoding]::UTF8.GetBytes($line)
    $stream=New-Object IO.FileStream((Join-Path $Directory 'journal.jsonl'),[IO.FileMode]::Append,[IO.FileAccess]::Write,[IO.FileShare]::Read,4096,[IO.FileOptions]::WriteThrough)
    try{$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)}finally{$stream.Dispose()}
}
function Set-SRProperty($Object,[string]$Name,$Value){if($Object -is [Collections.IDictionary]){$Object[$Name]=$Value}else{$Object|Add-Member -NotePropertyName $Name -NotePropertyValue $Value -Force}}
function Save-SRContext($Frame){$text=ConvertTo-Json -InputObject $Frame -Depth 100 -Compress;$hash=([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($text)))).Replace('-','');$file=Join-Path $Frame.runDir ('context-'+$hash+'.json');if(![IO.File]::Exists($file)){Write-SRAtomic $file $text};Set-SRProperty $Frame 'contextFile' $file;Set-SRProperty $Frame 'contextHash' $hash}
function Get-SRCompact($Frame){$out=[ordered]@{bridge=$true};foreach($name in @('version','runId','runDir','phase','settings','cursor','trace','reconcile','approvedFingerprint','startedAt','objectStartedAt','contextFile','contextHash','workerId','resumeConfirmedStop','objectKey')){if($null -ne $Frame.$name){$out[$name]=$Frame.$name}};if($Frame.plan -and $Frame.cursor -lt @($Frame.plan.ops).Count){$out.objectKey=$Frame.plan.ops[$Frame.cursor].key};return $out}
function Save-SRCheckpoint($Frame){if(!$Frame.contextFile){Save-SRContext $Frame};Write-SRAtomic (Join-Path $Frame.runDir 'checkpoint.json') (ConvertTo-Json -InputObject (Get-SRCompact $Frame) -Depth 100 -Compress)}
function Expand-SRContext($Frame){
    if(!$Frame.bridge){return $Frame};if(!$Frame.contextFile -or (Get-FileHash -LiteralPath $Frame.contextFile -Algorithm SHA256).Hash -ne $Frame.contextHash){throw 'Immutable execution context hash differs. Replan; no write.'}
    $full=Get-Content -LiteralPath $Frame.contextFile -Raw -Encoding UTF8|ConvertFrom-Json
    foreach($p in $Frame.PSObject.Properties){if($p.Name -ne 'bridge'){Set-SRProperty $full $p.Name $p.Value}}
    $verified=Join-Path $Frame.runDir 'verified-questions.jsonl';if((Test-Path -LiteralPath $verified) -and $full.inventory){$byId=@{};foreach($q in $full.inventory.questions){$byId[$q.id]=$q};foreach($line in Get-Content -LiteralPath $verified){if($line.Trim()){$q=$line|ConvertFrom-Json;$byId[$q.id]=$q}};$full.inventory.questions=@($byId.Values)}
    $journal=Join-Path $Frame.runDir 'journal.jsonl';if((Test-Path -LiteralPath $journal) -and $full.inventory){$map=@{};foreach($q in $full.inventory.questions){$map[$q.id]=$q};foreach($line in Get-Content -LiteralPath $journal){if(!$line.Trim()){continue};$event=$line|ConvertFrom-Json;if($event.event -eq 'OUTCOME' -and $event.outcome.record -and $event.outcome.status -in @('CREATED_VERIFIED','UPDATED_VERIFIED','RECONCILED_VERIFIED') -and $event.outcome.module -in @('screening_questions','job_specific_questions')){$map[$event.outcome.record.id]=$event.outcome.record}};$full.inventory.questions=@($map.Values)}
    return $full
}
function Read-SRXml($Zip,[string]$Part) {
    $entry=$Zip.GetEntry($Part);if(!$entry){throw "Missing workbook XML part: $Part"}
    $stream=$entry.Open();$reader=$null
    try{$settings=New-Object Xml.XmlReaderSettings;$settings.DtdProcessing=[Xml.DtdProcessing]::Prohibit;$settings.XmlResolver=$null;$settings.MaxCharactersInDocument=67108864;$reader=[Xml.XmlReader]::Create($stream,$settings);$doc=New-Object Xml.XmlDocument;$doc.XmlResolver=$null;$doc.Load($reader);return ,$doc}
    finally{if($reader){$reader.Dispose()};$stream.Dispose()}
}
function Get-SRRichStrike($Node){
    $runs=$Node.SelectNodes("./*[local-name()='r'] | ./*[local-name()='is']/*[local-name()='r']")
    if(!$runs.Count){return 'style'}
    $seen=$false
    foreach($run in $runs){
        if(!(Get-SRText $run).Trim()){continue}
        $flag=$run.SelectSingleNode("./*[local-name()='rPr']/*[local-name()='strike']")
        if(!$flag -or $flag.GetAttribute('val') -in @('0','false','off')){return 'keep'}
        $seen=$true
    }
    if($seen){return 'strike'}
    return 'keep'
}
function Get-SRText($Node) { (@($Node.SelectNodes(".//*[local-name()='t' and not(ancestor::*[local-name()='rPh'])]"))|ForEach-Object{$_.InnerText}) -join '' }
function Resolve-SRFill($Fill,$Theme,[bool]$Conditional) {
    $result=@{rgb=$null;source='none';effectiveKnown=(!$Conditional)}
    if(!$Fill){return $result};[xml]$xml=$Fill;$pattern=$xml.SelectSingleNode("//*[local-name()='patternFill']")
    if(!$pattern -or $pattern.GetAttribute('patternType') -ne 'solid'){return $result}
    $color=$pattern.SelectSingleNode("./*[local-name()='fgColor']");if(!$color){return $result};$rgb=''
    if($color.HasAttribute('rgb')){$rgb=$color.GetAttribute('rgb');$result.source='direct'}
    elseif($color.HasAttribute('indexed')){$index=[int]$color.GetAttribute('indexed');$palette=@('000000','FFFFFF','FF0000','00FF00','0000FF','FFFF00','FF00FF','00FFFF','000000','FFFFFF');if($index -lt $palette.Count){$rgb=$palette[$index]};$result.source='indexed'}
    elseif($color.HasAttribute('theme')){$index=[int]$color.GetAttribute('theme');if($index -lt $Theme.Count){$rgb=$Theme[$index]};$result.source='theme'}
    if($rgb.Length -eq 8){$rgb=$rgb.Substring(2)}
    if($rgb -match '^[a-fA-F0-9]{6}$'){
        $tint=0.0;if($color.HasAttribute('tint')){$tint=[double]::Parse($color.GetAttribute('tint'),[Globalization.CultureInfo]::InvariantCulture)}
        $channels=@();for($i=0;$i -lt 6;$i+=2){$n=[Convert]::ToInt32($rgb.Substring($i,2),16);$v=if($tint -lt 0){$n*(1+$tint)}else{$n*(1-$tint)+255*$tint};$channels+=([Math]::Max(0,[Math]::Min(255,[Math]::Round($v)))).ToString('X2')}
        $result.rgb=$channels -join ''
    }else{$result.effectiveKnown=$false}
    return $result
}
function Test-SRSelectedWorksheet([string]$Name,[string[]]$Modules){
    $n=$Name.ToLowerInvariant() -replace '[^a-z0-9]',''
    $known=@{
        screeningquestions='screening_questions';screeningquestionlibrary='screening_questions'
        jobspecificquestions='job_specific_questions';screeningquestionsets='question_sets';questionsets='question_sets'
        jobspecificquestionsets='job_specific_sets';jobspecificsets='job_specific_sets'
        accessgroups='access_groups';offertemplates='offer_templates';applicationfields='application_fields';communicationtemplates='communication_templates'
    }
    if($n -eq 'instructions'){return $false}
    if(!$known.ContainsKey($n)){return $true} # unknown and dependency sheets may contain mixed tables
    if($Modules -contains $known[$n]){return $true}
    if($known[$n] -eq 'screening_questions' -and $Modules -contains 'question_sets'){return $true}
    if($known[$n] -eq 'job_specific_questions' -and $Modules -contains 'job_specific_sets'){return $true}
    return $false
}
function Read-SRWorkbook([string]$WorkbookPath,[switch]$SkipDocuments,[scriptblock]$OnProgress,[int]$MaxSeconds=180,[string[]]$SelectedModules=@()) {
    $progressState=@{rows=0};$progress={param($Stage,$Sheet,$Row,$Done,$Total) if($watch.Elapsed.TotalSeconds -gt $MaxSeconds){throw 'Workbook processing exceeded its 180-second boundary. Split very large sheets or inspect the workbook; no write occurred.'};if($OnProgress){& $OnProgress $Stage $Sheet $Row $Done $Total}}
    $watch=[Diagnostics.Stopwatch]::StartNew()
    if(!(Test-Path -LiteralPath $WorkbookPath -PathType Leaf)){throw 'Select a saved local workbook.'}
    if([IO.Path]::GetExtension($WorkbookPath) -notin @('.xlsx','.xlsm')){throw 'Only XLSX and XLSM files are supported.'}
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    & $progress 'Opening workbook' '' 0 0 0
    $zip=[IO.Compression.ZipFile]::OpenRead($WorkbookPath)
    try{
        $expanded=($zip.Entries|Measure-Object Length -Sum).Sum;$fillCache=@{};$parts=New-Object 'System.Collections.Generic.HashSet[string]';foreach($entry in $zip.Entries){if(!$parts.Add($entry.FullName)){throw 'Workbook contains duplicate archive parts.'}}
        if($expanded -gt 268435456){throw 'Workbook expanded XML exceeds the 256 MB processing safety boundary.'}
        $wb=Read-SRXml $zip 'xl/workbook.xml';$date1904=$false;$wbPr=$wb.SelectSingleNode("//*[local-name()='workbookPr']");if($wbPr){$date1904=$wbPr.GetAttribute('date1904') -in @('1','true')};$rels=Read-SRXml $zip 'xl/_rels/workbook.xml.rels';$targets=@{}
        foreach($r in $rels.SelectNodes("//*[local-name()='Relationship']")){if($r.GetAttribute('TargetMode') -ne 'External'){$targets[$r.GetAttribute('Id')]=$r.GetAttribute('Target')}}
        $shared=New-Object 'System.Collections.Generic.List[string]'
        $richStrings=@{}
        if($zip.GetEntry('xl/sharedStrings.xml')){foreach($s in (Read-SRXml $zip 'xl/sharedStrings.xml').SelectNodes("//*[local-name()='si']")){if($s.FirstChild.LocalName -eq 'r'){$richStrings[$shared.Count]=Get-SRRichStrike $s};$shared.Add((Get-SRText $s))}}
        $strikes=@();$fills=@();$xfs=@();$formats=@{};$theme=@()
        if($zip.GetEntry('xl/theme/theme1.xml')){foreach($c in (Read-SRXml $zip 'xl/theme/theme1.xml').SelectNodes("//*[local-name()='clrScheme']/*")){$n=$c.FirstChild;$theme+=if($n.HasAttribute('lastClr')){$n.GetAttribute('lastClr')}else{$n.GetAttribute('val')}}}
        if($zip.GetEntry('xl/styles.xml')){
            $styles=Read-SRXml $zip 'xl/styles.xml'
            foreach($font in $styles.SelectNodes("//*[local-name()='fonts']/*")){
                $strike=$font.SelectSingleNode("./*[local-name()='strike']")
                $strikes+=($null -ne $strike -and $strike.GetAttribute('val') -notin @('0','false','off'))
            }
            foreach($f in $styles.SelectNodes("//*[local-name()='fills']/*")){$fills+= $f.OuterXml}
            foreach($f in $styles.SelectNodes("//*[local-name()='cellXfs']/*")){$xfs+= @{strike=($f.GetAttribute('applyFont') -ne '0' -and $strikes[[int]$f.GetAttribute('fontId')] -eq $true);fillId=[int]$f.GetAttribute('fillId');numFmtId=[int]$f.GetAttribute('numFmtId') }}
            foreach($f in $styles.SelectNodes("//*[local-name()='numFmts']/*")){$formats[[int]$f.GetAttribute('numFmtId')]=$f.GetAttribute('formatCode')}
        }
        $sheets=New-Object 'System.Collections.Generic.List[object]'
        foreach($sh in $wb.SelectNodes("//*[local-name()='sheets']/*[local-name()='sheet']")){
            $name=$sh.GetAttribute('name')
            if($SelectedModules.Count -gt 0 -and !(Test-SRSelectedWorksheet $name $SelectedModules)){continue}
            & $progress 'Reading worksheet' $name 0 0 0;$state=$sh.GetAttribute('state');if(!$state){$state='visible'}
            $id=($sh.Attributes|Where-Object{$_.LocalName -eq 'id'}|Select-Object -First 1).Value
            $target=$targets[$id];if(!$target){throw 'Workbook worksheet relationship is missing.'}
            $part=([Uri]::new([Uri]'https://local.invalid/xl/workbook.xml',$target)).AbsolutePath.TrimStart('/')
            if($part -notmatch '^xl/worksheets/'){continue}
            if($state -ne 'visible'){$sheets.Add(@{name=$name;state=$state;rows=@();merges=@()});continue}
            $doc=Read-SRXml $zip $part;$columns=@($doc.SelectNodes("//*[local-name()='cols']/*"));$hasConditional=($doc.SelectNodes("//*[local-name()='conditionalFormatting']").Count -gt 0);$rows=New-Object 'System.Collections.Generic.List[object]'
            $rowNodes=$doc.SelectNodes("//*[local-name()='sheetData']/*[local-name()='row']");$sheetRows=0
            foreach($row in $rowNodes){
                if($sheetRows % 200 -eq 0){& $progress 'Reading rows' $name ([int]$row.GetAttribute('r')) $sheetRows $rowNodes.Count};$sheetRows++;$progressState.rows++
                $cells=[ordered]@{}
                foreach($c in $row.SelectNodes("./*[local-name()='c']")){
                    $ref=$c.GetAttribute('r');if($ref -notmatch '^([A-Z]+)[0-9]+$'){throw 'Invalid cell reference.'};$col=$Matches[1]
                    $rich='style';$t=$c.GetAttribute('t');$node=$c.SelectSingleNode("./*[local-name()='v']");$value=if($node){$node.InnerText}else{''};$original=$value
                    if($t -eq 's' -and $value -ne ''){if([int]$value -ge $shared.Count){throw 'Shared string index is invalid.'};if($richStrings.ContainsKey([int]$value)){$rich=$richStrings[[int]$value]};$value=$shared[[int]$value];$original=$value}
                    elseif($t -eq 'inlineStr'){$rich=Get-SRRichStrike $c;$value=Get-SRText $c;$original=$value}
                    elseif($t -eq 'b'){$value=($value -eq '1');$original=$value}
                    $style=0;if($c.HasAttribute('s')){$style=[int]$c.GetAttribute('s')}elseif($row.HasAttribute('s')){$style=[int]$row.GetAttribute('s')}else{foreach($column in $columns){ $letters=$col.ToCharArray();$ci=0;foreach($ch in $letters){$ci=$ci*26+[int]$ch-64};if($ci -ge [int]$column.GetAttribute('min') -and $ci -le [int]$column.GetAttribute('max') -and $column.HasAttribute('style')){$style=[int]$column.GetAttribute('style')}}}
                    $fill='';$numberFormat=''
                    if($style -lt $xfs.Count){$xf=$xfs[$style];if($xf.fillId -lt $fills.Count){$fill=$fills[$xf.fillId]};$numberFormat=$formats[$xf.numFmtId]}
                    if((!$t -or $t -eq 'n') -and $value -match '^\d+$' -and $numberFormat -match '^0+$'){$value=$value.PadLeft($numberFormat.Length,'0')}
                    $formula=$c.SelectSingleNode("./*[local-name()='f']")
                    $conditional=$hasConditional
                    $dateValue=$null;if((!$t -or $t -eq 'n') -and $original -and (($style -lt $xfs.Count -and $xfs[$style].numFmtId -in @(14,15,16,17,18,19,20,21,22,45,46,47)) -or $numberFormat -match '(?i)[yd]')){try{$serial=[double]::Parse($original,[Globalization.CultureInfo]::InvariantCulture);if($date1904){$serial+=1462};$dateValue=[DateTime]::FromOADate($serial).ToString('o')}catch{}}
                    $fillKey=[string]$style+'|'+[string]$conditional;if(!$fillCache.ContainsKey($fillKey)){$fillCache[$fillKey]=Resolve-SRFill $fill $theme $conditional}
                    $cells[$col]=@{strike=($rich -eq 'strike' -or ($rich -eq 'style' -and $style -lt $xfs.Count -and $xfs[$style].strike));value=$value;raw=$original;type=$t;style=$style;fill=$fill;fillInfo=$fillCache[$fillKey];numberFormat=$numberFormat;dateValue=$dateValue;formula=if($formula){$formula.InnerText}else{$null};cachedResultAvailable=($null -ne $node);precisionRisk=((!$t -or $t -eq 'n') -and $original -match '(?i)e[+-]?\d|^\d{16,}$')}
                }
                $rows.Add(@{r=[int]$row.GetAttribute('r');hidden=($row.GetAttribute('hidden') -eq '1');cells=$cells})
            }
            $merges=@($doc.SelectNodes("//*[local-name()='mergeCells']/*")|ForEach-Object{$_.GetAttribute('ref')})
            $sheets.Add(@{name=$name;state=$state;rows=$rows.ToArray();merges=$merges;conditionalFormattingPresent=($doc.SelectNodes("//*[local-name()='conditionalFormatting']").Count -gt 0)})
        }
    }finally{$zip.Dispose()}
    $fileHash=(Get-FileHash -LiteralPath $WorkbookPath -Algorithm SHA256).Hash.ToLowerInvariant();$watch.Stop()
    $book=@{path=$WorkbookPath;fingerprint=$fileHash;sheets=$sheets.ToArray();parseMilliseconds=$watch.Elapsed.TotalMilliseconds;macrosExecuted=$false};$book.documents=if($SkipDocuments){@()}else{Get-SRWorkbookDocuments $book};& $progress 'Workbook ready' '' 0 $progressState.rows $progressState.rows;return $book
}
function Test-SROfferDocument([string]$RequestedPath,[string]$WorkbookDirectory) {
    $result=@{requestedPath=$RequestedPath;status='INVALID';reason='';validationBoundary='Local file structure only; vendor merge-token/availability/language validation NOT_RUN'}
    try {
        if(!$RequestedPath.Trim() -or $RequestedPath -match '^[a-z]+://' -or $RequestedPath.StartsWith('\\')){throw 'Use a local document path; URLs and network paths are not accepted.'}
        $path=if([IO.Path]::IsPathRooted($RequestedPath)){[IO.Path]::GetFullPath($RequestedPath)}else{[IO.Path]::GetFullPath((Join-Path $WorkbookDirectory $RequestedPath))}
        $file=Get-Item -LiteralPath $path -ErrorAction Stop
        if($file.PSIsContainer -or $file.Length -eq 0 -or $file.Length -gt 2MB){throw 'Select a nonempty local document at most 2 MiB, following the SAP Academy template size limit.'}
        $extension=$file.Extension.ToLowerInvariant();if($extension -notin @('.doc','.docx','.odt')){throw 'Only DOC, DOCX and ODT template documents are recognized.'}
        $stream=[IO.File]::OpenRead($path);try{$signature=New-Object byte[] 8;[void]$stream.Read($signature,0,8)}finally{$stream.Dispose()}
        if($extension -eq '.doc'){
            if(([BitConverter]::ToString($signature)) -ne 'D0-CF-11-E0-A1-B1-1A-E1'){throw 'DOC does not have the expected OLE container signature.'}
            $result.structure='OLE signature precheck; Word binary content and merge tokens unverified';throw 'DOC binary Word structure requires manual validation; use a reviewed DOCX or ODT for automatic local structural checks.'
        } else {
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            $archive=[IO.Compression.ZipFile]::OpenRead($path)
            try {
                $total=[long]0;$names=New-Object 'System.Collections.Generic.HashSet[string]'
                foreach($entry in $archive.Entries){$total+=$entry.Length;if(!$names.Add($entry.FullName) -or $entry.Length -gt 50MB -or $total -gt 200MB -or $entry.FullName -match '(^/|(^|/)\.\.(/|$)|vbaProject\.bin$|word/embeddings/|Object[0-9]+(/|$))'){throw 'Unsafe, duplicated, oversized or macro-enabled archive parts.'}}
                if($extension -eq '.docx'){
                    if(!$archive.GetEntry('[Content_Types].xml')){throw 'DOCX content-type metadata is missing.'}
                    $doc=Read-SRXml $archive 'word/document.xml'
                    if($doc.DocumentElement.LocalName -ne 'document' -or $doc.DocumentElement.NamespaceURI -ne 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'){throw 'DOCX document root is invalid.'}
                    $result.mergeTokens=@([regex]::Matches($doc.DocumentElement.InnerText,'<<([^<>]+)>>')|ForEach-Object{$_.Groups[1].Value}|Select-Object -Unique);$result.structure='DOCX package and document XML parsed; merge-token meaning unverified'
                } else {
                    $entry=$archive.GetEntry('mimetype');if(!$entry){throw 'ODT mimetype is missing.'};$reader=New-Object IO.StreamReader($entry.Open());try{$mime=$reader.ReadToEnd()}finally{$reader.Dispose()}
                    if($mime -ne 'application/vnd.oasis.opendocument.text'){throw 'ODT mimetype is invalid.'}
                    $doc=Read-SRXml $archive 'content.xml';if($doc.DocumentElement.NamespaceURI -ne 'urn:oasis:names:tc:opendocument:xmlns:office:1.0'){throw 'ODT content root is invalid.'};$result.mergeTokens=@([regex]::Matches($doc.DocumentElement.InnerText,'<<([^<>]+)>>')|ForEach-Object{$_.Groups[1].Value}|Select-Object -Unique);$result.structure='ODT package and content XML parsed; merge-token meaning unverified'
                }
            } finally {$archive.Dispose()}
        }
        $result.status='VALID';$result.fileName=$file.Name;$result.extension=$extension;$result.bytes=$file.Length;$result.sha256=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
    } catch {$result.reason=$_.Exception.Message}
    return $result
}
function Get-SRWorkbookDocuments($Book) {
    $paths=New-Object 'System.Collections.Generic.HashSet[string]'
    foreach($sheet in $Book.sheets){if($sheet.state -ne 'visible'){continue};$column=$null
        foreach($row in $sheet.rows){$new=$null;foreach($c in $row.cells.Keys){$name=([string]$row.cells[$c].value).Normalize([Text.NormalizationForm]::FormKC).ToLowerInvariant() -replace '[^\p{L}\p{Nd}]','';if($name -in @('documentpath','filepath')){$new=$c}}
            if($new){$column=$new;continue};if($column -and $row.cells.Contains($column)){$cell=$row.cells[$column];$value=[string]$cell.value;if($value.Trim() -and !$cell.formula -and $cell.type -ne 'e'){[void]$paths.Add($value)}}
        }
    }
    $results=@();foreach($path in $paths){$results+=Test-SROfferDocument $path ([IO.Path]::GetDirectoryName($Book.path))};return ,$results
}

function Get-SRDetectedModules($Book) {
    $detected=New-Object 'System.Collections.Generic.HashSet[string]'
    foreach($sheet in $Book.sheets){if($sheet.state -ne 'visible'){continue};$previous=@{};foreach($row in $sheet.rows){
        $headers=@($row.cells.Values|ForEach-Object{([string]$_.value).Normalize([Text.NormalizationForm]::FormKC).ToLowerInvariant() -replace '[^\p{L}\p{Nd}]',''})
        foreach($column in $row.cells.Keys){if($previous.Contains($column)){$headers+=(([string]$previous[$column].value+' '+[string]$row.cells[$column].value).Normalize([Text.NormalizationForm]::FormKC).ToLowerInvariant() -replace '[^\p{L}\p{Nd}]','')}};$previous=$row.cells
        if(@($headers|Where-Object{$_ -in @('setname','questionsetname','screeningquestionsetname','jobspecificquestionsetname')}).Count){if($sheet.name -match '(?i)job.?specific' -or $headers -contains 'jobspecificquestionsetname'){[void]$detected.Add('job_specific_sets')}else{[void]$detected.Add('question_sets')}}
        if(@($headers|Where-Object{$_ -in @('applicationfieldname','fieldname')}).Count -and $headers -contains 'fieldtype'){[void]$detected.Add('application_fields')}
        if(@($headers|Where-Object{$_ -in @('communicationtemplatename','templatename')}).Count -and @($headers|Where-Object{$_ -in @('templatetype','communicationtype')}).Count -and $headers -contains 'emailbody'){[void]$detected.Add('communication_templates')}
        if(@($headers|Where-Object{$_ -in @('groupname','accessgroupname')}).Count){[void]$detected.Add('access_groups')}
        if(@($headers|Where-Object{$_ -in @('templatename','offertemplatename')}).Count -and @($headers|Where-Object{$_ -in @('documentpath','filepath')}).Count){[void]$detected.Add('offer_templates')}
        if(@($headers|Where-Object{$_ -in @('questiontype','fieldtype')}).Count -and @($headers|Where-Object{$_ -in @('questionname','questiontitle','screeningquestionname','technicalname')}).Count -and !@($headers|Where-Object{$_ -in @('setname','questionsetname','screeningquestionsetname','jobspecificquestionsetname')}).Count){
            if($sheet.name -match '(?i)job.?specific'){[void]$detected.Add('job_specific_questions')}
            elseif($sheet.name -match '(?i)screening.?question'){[void]$detected.Add('screening_questions')}
            else {[void]$detected.Add('screening_questions');[void]$detected.Add('job_specific_questions')}
        }
    }}
    return ,@($detected)
}
function Read-SRWorkbookInteractive([string]$Path) {
    Add-Type -AssemblyName System.Windows.Forms;Add-Type -AssemblyName System.Drawing
    $f=New-Object Windows.Forms.Form;$f.Text='Reading implementation workbook';$f.Size=New-Object Drawing.Size(620,210);$f.StartPosition='CenterScreen';$f.FormBorderStyle='FixedDialog';$f.MaximizeBox=$false
    $label=New-Object Windows.Forms.Label;$label.SetBounds(20,20,560,60);$label.Text='Opening saved workbook. No Excel or macros will run.';$f.Controls.Add($label)
    $bar=New-Object Windows.Forms.ProgressBar;$bar.SetBounds(20,85,560,22);$bar.Style='Marquee';$f.Controls.Add($bar)
    $cancel=New-Object Windows.Forms.Button;$cancel.Text='Cancel import';$cancel.SetBounds(440,120,140,30);$f.Controls.Add($cancel)
    $state=@{cancelled=$false};$cancel.Add_Click({$state.cancelled=$true;$cancel.Enabled=$false;$label.Text='Cancelling import...'});$f.Add_FormClosing({$state.cancelled=$true})
    $progress={param($stage,$sheet,$row,$done,$total) [Windows.Forms.Application]::DoEvents();if($state.cancelled){throw [OperationCanceledException]::new('Workbook import cancelled. No writes occurred.')};$label.Text=$stage+$(if($sheet){' - '+$sheet}else{''})+$(if($row){' - worksheet row '+$row}else{''});if($total -gt 0){$bar.Style='Continuous';$bar.Maximum=$total;$bar.Value=[Math]::Min($total,$done)};[Windows.Forms.Application]::DoEvents()}
    try{$f.Show();[Windows.Forms.Application]::DoEvents();return Read-SRWorkbook $Path -SkipDocuments -OnProgress $progress}finally{$f.Dispose()}
}
function New-SRRunSettings($Modules,[string]$Mode,[string]$TenantId,[string]$VisibleLabel,[bool]$Confirmed,[bool]$Authorized,[string]$Discovery,[bool]$Hidden,[int]$DiversityPolicy) {
    $allowed=@('screening_questions','job_specific_questions','question_sets','job_specific_sets','access_groups','offer_templates','application_fields','communication_templates')
    if(!@($Modules).Count -or @($Modules|Where-Object{$_ -notin $allowed}).Count){throw 'Select at least one recognized configuration module.'}
    if($Discovery -notin @('AUTO','FULL','TARGETED') -or $DiversityPolicy -notin @(0,1,2)){throw 'Invalid discovery or diversity policy.'}
    if($Mode -notin @('Analyze','Create','Update')){throw 'Select Analyze, Create or Update.'}
    $tenant=$TenantId.Trim();$target=$null
    if($tenant){if($tenant -notmatch '^[a-zA-Z0-9_-]{3,100}$'){throw 'Tenant ID must match the visible banner exactly.'}
        $label=$VisibleLabel.Normalize([Text.NormalizationForm]::FormKC).Trim() -replace '\s+',' '
        if($label){if(!$Confirmed -or $label.Length -gt 350 -or !$label.EndsWith('('+$tenant+')',[StringComparison]::Ordinal)){throw 'Confirm the exact full visible tenant banner ending with the supplied ID in parentheses.'};$target=@{kind='VISIBLE_TENANT_ID';label=$label;confirmed=$true}}
    }
    else {$label=$VisibleLabel.Normalize([Text.NormalizationForm]::FormKC).Trim() -replace '\s+',' ';if(!$Confirmed -or $label.Length -gt 180 -or $label -notmatch '(?i)\b(dev|test|demo|sandbox)\b'){throw 'Without a tenant ID, supply the exact unique visible DEV/test/demo/sandbox label and confirm the test environment. A company name alone is insufficient.'};$target=@{kind='VISIBLE_TEST_LABEL';label=$label;testConfirmed=$true}}
    if($Mode -ne 'Analyze' -and !$tenant -and @($Modules|Where-Object{$_ -in @('access_groups','communication_templates')}).Count){throw 'Access Group and Communication Template writes require an exact tenant ID.'}
    if($Mode -ne 'Analyze' -and !$Authorized){throw 'Execution requires explicit authorization for the captured integration in the selected tenant.'}
    $settings=@{interactiveResolution=$true;modules=@($Modules|Select-Object -Unique);mode=$Mode;tenantId=$tenant;internalApproved=$Authorized;discoveryMode=$Discovery;policy=@{includeHiddenRows=$Hidden;diversityBlankNo=($DiversityPolicy -eq 1);diversityColorPolicy=if($DiversityPolicy -eq 2){'BLACK_BLANK_NO'}else{'STRICT'}}}
    if($target){$settings.target=$target};return $settings
}
function Import-SRWebSettings([string]$Path) {
    if((Get-Item -LiteralPath $Path).Length -gt 16384){throw 'Settings file exceeds size limit.'}
    $j=Get-Content -LiteralPath $Path -Raw -Encoding UTF8|ConvertFrom-Json
    if($j.schema -ne 'SR_RUN_SELECTION_V1' -or $j.modules -isnot [Array] -or $j.confirmed -isnot [bool] -or $j.authorized -isnot [bool] -or $j.hidden -isnot [bool] -or ($j.diversityPolicy -isnot [int] -and $j.diversityPolicy -isnot [long])){throw 'Invalid operation selection file.'}
    foreach($k in @('mode','tenantId','visibleLabel','discovery')){if($j.$k -isnot [string]){throw ('Invalid settings field: '+$k)}}
    if(@($j.modules|Where-Object{$_ -isnot [string]}).Count){throw 'Invalid module identifiers.'}
    return New-SRRunSettings $j.modules $j.mode $j.tenantId $j.visibleLabel $j.confirmed $j.authorized $j.discovery $j.hidden $j.diversityPolicy
}
function Show-SRSettings($Book) {
    Add-Type -AssemblyName System.Windows.Forms;Add-Type -AssemblyName System.Drawing
    if($script:SRSelectorPath -and (Test-Path -LiteralPath $script:SRSelectorPath)){
        $choice=[Windows.Forms.MessageBox]::Show('Use the browser operation selector? Yes opens the local webpage. No uses the native Windows form.','Choose configuration operations','YesNoCancel','Question')
        if($choice -eq 'Cancel'){return $null}
        if($choice -eq 'Yes'){
            Start-Process -FilePath $script:SRSelectorPath
            [void][Windows.Forms.MessageBox]::Show('Choose modules, mode and target in the webpage. Download the selection JSON, then select that file. A separate plan approval is still required.','Import operation selection','OK','Information')
            $selection=New-Object Windows.Forms.OpenFileDialog;$selection.Title='Choose downloaded SR selection JSON';$selection.Filter='SR operation selection (*.json)|*.json'
            try{if($selection.ShowDialog() -ne 'OK'){return $null};return Import-SRWebSettings $selection.FileName}finally{$selection.Dispose()}
        }
    }
    $f=New-Object Windows.Forms.Form;$f.Text='SmartRecruiters - Choose what to build';$f.Size=New-Object Drawing.Size(900,760);$f.MinimumSize=New-Object Drawing.Size(900,760);$f.StartPosition='CenterScreen';$f.AutoScaleMode='Dpi'
    $layout=New-Object Windows.Forms.TableLayoutPanel;$layout.Dock='Fill';$layout.Padding=New-Object Windows.Forms.Padding(20);$layout.ColumnCount=2;$layout.RowCount=10
    [void]$layout.ColumnStyles.Add((New-Object Windows.Forms.ColumnStyle('Percent',55)));[void]$layout.ColumnStyles.Add((New-Object Windows.Forms.ColumnStyle('Percent',45)))
    foreach($height in @(54,28,160,36,45,55,55,62,95,45)){[void]$layout.RowStyles.Add((New-Object Windows.Forms.RowStyle('Absolute',$height)))};$f.Controls.Add($layout)
    $intro=New-Object Windows.Forms.Label;$intro.Text=([IO.Path]::GetFileName($Book.path))+' - '+$Book.sheets.Count+' worksheets. Select only the configurations you want. Other modules will not be executed.';$intro.Dock='Fill';$layout.Controls.Add($intro,0,0);$layout.SetColumnSpan($intro,2)
    $title=New-Object Windows.Forms.Label;$title.Text='1. What do you want to build?';$title.Dock='Fill';$layout.Controls.Add($title,0,1)
    $modeLabel=New-Object Windows.Forms.Label;$modeLabel.Text='2. Review or execute';$modeLabel.Dock='Fill';$layout.Controls.Add($modeLabel,1,1)
    $detected=Get-SRDetectedModules $Book;$ids=@('screening_questions','job_specific_questions','question_sets','job_specific_sets','access_groups','offer_templates','application_fields','communication_templates');$names=@('Screening Questions','Job-Specific Questions','Screening Question Sets','Job-Specific Sets - review only','Access Groups - create/update and detail verification','Offer Templates - local validation only','Application Fields - review only','Communication Templates - generic email creation')
    $list=New-Object Windows.Forms.CheckedListBox;$list.Dock='Fill';$list.CheckOnClick=$true;$list.IntegralHeight=$false
    for($i=0;$i -lt $ids.Count;$i++){[void]$list.Items.Add($names[$i]+$(if($detected -contains $ids[$i]){' [table detected]'}else{' [no table detected]'}),$false)};$layout.Controls.Add($list,0,2)
    $modePanel=New-Object Windows.Forms.FlowLayoutPanel;$modePanel.Dock='Fill';$modePanel.FlowDirection='TopDown';$modePanel.WrapContents=$false
    $mode=New-Object Windows.Forms.ComboBox;$mode.DropDownStyle='DropDownList';$mode.Width=320;[void]$mode.Items.AddRange(@('Analyze','Create','Update'));$mode.SelectedIndex=0;$modePanel.Controls.Add($mode)
    $modeHelp=New-Object Windows.Forms.Label;$modeHelp.Size=New-Object Drawing.Size(320,90);$modeHelp.Text='Analyze produces a review report. Create and Update request batch approval before any supported write. Unsupported capabilities remain explicit review records.';$modePanel.Controls.Add($modeHelp);$layout.Controls.Add($modePanel,1,2)
    $choose=New-Object Windows.Forms.FlowLayoutPanel;$choose.Dock='Fill';$chooseDetected=New-Object Windows.Forms.Button;$chooseDetected.Text='Select detected';$chooseDetected.Width=150;$choose.Controls.Add($chooseDetected);$clear=New-Object Windows.Forms.Button;$clear.Text='Clear selection';$clear.Width=150;$choose.Controls.Add($clear);$layout.Controls.Add($choose,0,3)
    $chooseDetected.Add_Click({for($i=0;$i -lt $ids.Count;$i++){$list.SetItemChecked($i,($detected -contains $ids[$i]))}});$clear.Add_Click({for($i=0;$i -lt $ids.Count;$i++){$list.SetItemChecked($i,$false)}})
    $targetTitle=New-Object Windows.Forms.Label;$targetTitle.Text='3. Identify the authorized tenant. ID + exact full banner permits non-test targeting.';$targetTitle.Dock='Fill';$layout.Controls.Add($targetTitle,0,4);$layout.SetColumnSpan($targetTitle,2)
    $tenant=New-Object Windows.Forms.TextBox;$tenant.Dock='Top';$tenant.AccessibleName='Tenant ID (required for non-test target)';$tenantLabel=New-Object Windows.Forms.Label;$tenantLabel.Text='Tenant ID shown in banner (if available)';$tenantLabel.Dock='Top';$tenantPanel=New-Object Windows.Forms.Panel;$tenantPanel.Dock='Fill';$tenantPanel.Controls.Add($tenant);$tenant.Top=24;$tenant.Dock='None';$tenant.Width=420;$tenantPanel.Controls.Add($tenantLabel);$layout.Controls.Add($tenantPanel,0,5)
    $visibleLabel=New-Object Windows.Forms.TextBox;$visibleLabel.Width=335;$visibleLabel.Top=24;$visibleLabel.AccessibleName='Exact full visible banner';$labelCaption=New-Object Windows.Forms.Label;$labelCaption.Text='Full visible banner (required for non-test)';$labelCaption.Dock='Top';$labelPanel=New-Object Windows.Forms.Panel;$labelPanel.Dock='Fill';$labelPanel.Controls.Add($visibleLabel);$labelPanel.Controls.Add($labelCaption);$layout.Controls.Add($labelPanel,1,5)
    $confirm=New-Object Windows.Forms.CheckBox;$confirm.Text='I confirm the exact banner identifies the tenant I am authorized to configure';$confirm.Dock='Fill';$layout.Controls.Add($confirm,0,6);$layout.SetColumnSpan($confirm,2)
    $authorize=New-Object Windows.Forms.CheckBox;$authorize.Text='I am authorized to use the captured integration in this tenant. No credentials or cookies are collected.';$authorize.Dock='Fill';$layout.Controls.Add($authorize,0,7);$layout.SetColumnSpan($authorize,2)
    $options=New-Object Windows.Forms.FlowLayoutPanel;$options.Dock='Fill';$options.FlowDirection='TopDown';$options.WrapContents=$false
    $hidden=New-Object Windows.Forms.CheckBox;$hidden.Text='Include hidden / filtered workbook rows';$hidden.Width=400;$options.Controls.Add($hidden)
    $diversity=New-Object Windows.Forms.ComboBox;$diversity.DropDownStyle='DropDownList';$diversity.Width=420;[void]$diversity.Items.AddRange(@('Diversity: require explicit Yes/No','Reviewed policy: blank Diversity means No','Reviewed policy: black-filled blank means No'));$diversity.SelectedIndex=0;$options.Controls.Add($diversity);$layout.Controls.Add($options,0,8)
    $discovery=New-Object Windows.Forms.ComboBox;$discovery.DropDownStyle='DropDownList';$discovery.Width=320;[void]$discovery.Items.AddRange(@('AUTO','FULL','TARGETED'));$discovery.SelectedIndex=0;$layout.Controls.Add($discovery,1,8)
    $buttons=New-Object Windows.Forms.FlowLayoutPanel;$buttons.Dock='Fill';$buttons.FlowDirection='RightToLeft';$cancel=New-Object Windows.Forms.Button;$cancel.Text='Cancel';$cancel.DialogResult='Cancel';$buttons.Controls.Add($cancel);$ok=New-Object Windows.Forms.Button;$ok.Text='Review selected modules';$ok.Width=200;$buttons.Controls.Add($ok);$layout.Controls.Add($buttons,0,9);$layout.SetColumnSpan($buttons,2);$f.CancelButton=$cancel
    $state=@{settings=$null};$ok.Add_Click({try{$modules=@();foreach($i in $list.CheckedIndices){$modules+=$ids[$i]};$state.settings=New-SRRunSettings $modules ([string]$mode.SelectedItem) $tenant.Text $visibleLabel.Text $confirm.Checked $authorize.Checked ([string]$discovery.SelectedItem) $hidden.Checked $diversity.SelectedIndex;$f.DialogResult='OK';$f.Close()}catch{[void][Windows.Forms.MessageBox]::Show($_.Exception.Message,'Review selection','OK','Warning')}})
    try{if($f.ShowDialog() -ne 'OK'){return $null};return $state.settings}finally{$f.Dispose()}
}

function Reset-SRResumeTrace($Frame){if($Frame.phase -ne 'EXECUTE'){return};if(@($Frame.trace|Where-Object{$_.request.write}).Count){Set-SRProperty $Frame 'reconcile' $true};Set-SRProperty $Frame 'trace' @()}
function Invoke-SRBootstrap {
    Add-Type -AssemblyName System.Windows.Forms
    $choice=[Windows.Forms.MessageBox]::Show('Resume an existing run? Choose No to select a new implementation workbook.','SmartRecruiters run','YesNoCancel')
    if($choice -eq 'Cancel'){return @{status='CANCELLED'}}
    if($choice -eq 'Yes'){
        $picker=New-Object Windows.Forms.OpenFileDialog;$picker.Title='Select checkpoint.json from the existing run';$picker.Filter='Run checkpoint|checkpoint.json'
        if($picker.ShowDialog() -ne 'OK'){return @{status='CANCELLED'}}
        $frame=Get-Content -LiteralPath $picker.FileName -Raw -Encoding UTF8|ConvertFrom-Json
        if(@($frame.settings.modules|Where-Object{$_ -notin @('screening_questions','job_specific_questions','question_sets','job_specific_sets','access_groups','offer_templates','application_fields','communication_templates')}).Count){throw 'This checkpoint contains a module outside the current product scope. Use the preserved historical runtime.'}
        if($frame.version -ne '1.3.3'){throw 'Checkpoint runtime version differs.'}
        if($frame.phase -eq 'COMPLETE'){throw 'This run is already complete. Its reports remain available.'}
        $frame.runDir=[IO.Path]::GetDirectoryName($picker.FileName)
        Set-SRProperty $frame 'workerId' ([Guid]::NewGuid().ToString('N'))
        if($frame.phase -eq 'EXECUTE'){if([Windows.Forms.MessageBox]::Show('Confirm the previous PAD execution has stopped. Active worker leases cannot be taken over; wait 120 seconds after prior activity.','Resume ownership','YesNo') -ne 'Yes'){return @{status='CANCELLED'}};Set-SRProperty $frame 'resumeConfirmedStop' $true;Enter-SRTenantLock $frame}
        Reset-SRResumeTrace $frame
        Add-SRJournal $frame.runDir @{at=[DateTime]::UtcNow.ToString('o');event='RESUME';cursor=$frame.cursor;reconcile=$frame.reconcile}
        return @{status='READY';runDir=$frame.runDir;targetUrl=if(@($frame.settings.modules|Where-Object{$_ -in @('screening_questions','job_specific_questions','question_sets')}).Count){'https://www.smartrecruiters.com/settings/screening-questions/library'}elseif($frame.settings.modules -contains 'access_groups'){'https://www.smartrecruiters.com/settings/permissions/access-groups'}elseif($frame.settings.modules -contains 'application_fields'){'https://www.smartrecruiters.com/settings/configuration/application-fields'}elseif($frame.settings.modules -contains 'communication_templates'){'https://www.smartrecruiters.com/settings/templates/communication-templates'}else{'https://www.smartrecruiters.com/settings/'};frameB64=(ConvertTo-SRB64 (Get-SRCompact $frame))}
    }
    $picker=New-Object Windows.Forms.OpenFileDialog;$picker.Title='Select implementation workbook';$picker.Filter='Excel workbooks|*.xlsx;*.xlsm'
    if($picker.ShowDialog() -ne 'OK'){return @{status='CANCELLED'}}
    $book=Read-SRWorkbookInteractive $picker.FileName
    $settings=Show-SRSettings $book;if(!$settings){return @{status='CANCELLED'}};if($settings.modules -contains 'offer_templates'){$book.documents=Get-SRWorkbookDocuments $book}
    $runId=[DateTime]::Now.ToString('yyyyMMdd_HHmmss')+'_'+[Guid]::NewGuid().ToString('N').Substring(0,8)
    $runDir=Join-Path $env:LOCALAPPDATA ('SR_Universal\Runs\'+$runId);[void][IO.Directory]::CreateDirectory($runDir)
    $frame=@{version='1.3.3';runId=$runId;runDir=$runDir;phase='DISCOVER';settings=$settings;workbook=$book;trace=@();cursor=0;reconcile=$false;approvedFingerprint='';startedAt=[DateTime]::UtcNow.ToString('o')}
    Save-SRCheckpoint $frame
    Add-SRJournal $runDir @{at=[DateTime]::UtcNow.ToString('o');event='RUN_STARTED';workbookHash=$book.fingerprint;settings=$settings}
    return @{status='READY';runDir=$frame.runDir;targetUrl=if(@($frame.settings.modules|Where-Object{$_ -in @('screening_questions','job_specific_questions','question_sets')}).Count){'https://www.smartrecruiters.com/settings/screening-questions/library'}elseif($frame.settings.modules -contains 'access_groups'){'https://www.smartrecruiters.com/settings/permissions/access-groups'}elseif($frame.settings.modules -contains 'application_fields'){'https://www.smartrecruiters.com/settings/configuration/application-fields'}elseif($frame.settings.modules -contains 'communication_templates'){'https://www.smartrecruiters.com/settings/templates/communication-templates'}else{'https://www.smartrecruiters.com/settings/'};frameB64=(ConvertTo-SRB64 (Get-SRCompact $frame))}
}
function Merge-SROutcome($Record,$Outcome){foreach($name in @('status','code','message','recordId','elapsedMs','details','creationStatus','verificationStatus','activationStatus','action')){if($null -ne $Outcome.$name){Set-SRProperty $Record $name $Outcome.$name}}}
function Get-SRSummary($Records){
    $s=[ordered]@{total=@($Records).Count;eligible=0;failed=0;unconfirmed=0;created=0;updated=0;alreadyExisting=0;duplicatesSkipped=0;conflicts=0;validationFailures=0;activationFailures=0;unresolved=0;fullyVerified=0;receiptVerified=0;questionsOmitted=0;redundantAssignmentsDeduplicated=0}
    foreach($r in $Records){if($r.status -notin @('DUPLICATE_SKIPPED','CONFLICT','REVIEW_REQUIRED','VALIDATION_FAILED','STANDARD_NOT_CREATED')){$s.eligible++};if($r.status -in @('VALIDATION_FAILED','FAILED_PRE_SAVE','ACTIVATION_FAILED')){$s.failed++};if($r.status -eq 'WRITE_UNCONFIRMED'){$s.unconfirmed++};if($r.details.creationStatus -eq 'CREATED' -or $r.status -eq 'CREATED_VERIFIED'){$s.created++};if($r.status -eq 'CREATED_RECEIPT_VERIFIED'){$s.receiptVerified++};if($r.status -eq 'UPDATED_VERIFIED'){$s.updated++};if($r.status -eq 'EXISTING_VERIFIED'){$s.alreadyExisting++};if($r.status -eq 'DUPLICATE_SKIPPED'){$s.duplicatesSkipped++};if($r.status -eq 'CONFLICT'){$s.conflicts++};if($r.status -in @('REVIEW_REQUIRED','VALIDATION_FAILED','FAILED_PRE_SAVE')){$s.validationFailures++};if($r.status -eq 'ACTIVATION_FAILED'){$s.activationFailures++};if($r.status -eq 'WRITE_UNCONFIRMED'){$s.unresolved++};if($r.status -in @('CREATED_VERIFIED','UPDATED_VERIFIED','EXISTING_VERIFIED','RECONCILED_VERIFIED')){$s.fullyVerified++};$s.questionsOmitted+=@($r.details.notices|Where-Object{$_.category -eq 'QUESTION_SKIPPED'}).Count;$s.redundantAssignmentsDeduplicated+=@($r.details.notices|Where-Object{$_.category -eq 'REDUNDANT_ASSIGNMENT'}).Count}
    return $s
}
function Get-SRErrorRows($Records){
    $rows=New-Object 'System.Collections.Generic.List[object]'
    foreach($r in $Records){$d=$r.details;if($r.status -in @('DUPLICATE_SKIPPED','CONFLICT','REVIEW_REQUIRED','VALIDATION_FAILED','FAILED_PRE_SAVE','CREATED_INACTIVE','ACTIVATION_FAILED','WRITE_UNCONFIRMED','TEXT_VERIFIED','CREATED_RECEIPT_VERIFIED')){$rows.Add([pscustomobject]@{severity=if($r.status -eq 'CREATED_RECEIPT_VERIFIED'){'WARNING'}else{'ERROR'};workbook=$d.workbook;worksheet=if($d.worksheet){$d.worksheet}else{$r.source.sheet};sourceRow=if($d.sourceRow){$d.sourceRow}else{$r.source.row};questionSetName=$d.questionSetName;name=$r.name;systemId=if($r.recordId){$r.recordId}else{$d.existingSystemId};jobAdType=$d.jobAdType;organization=$d.organization;criteriaResolution=$d.criteriaResolution;questionTitle=$d.questionTitle;questionId=$d.questionId;questions=$d.questions;errorCategory=$r.code;reason=$r.message;conflictingConfiguration=$d.conflictingConfiguration;conflictingAssignment=$d.conflictingAssignment;proposedAttributes=$d.proposedAttributes;action=$d.action;suggestedCorrection=$d.suggestedCorrection;creationStatus=$d.creationStatus;verificationStatus=$d.verificationStatus;activationStatus=$d.activationStatus})};foreach($n in @($d.notices|Where-Object{$_})){$rows.Add([pscustomobject]@{severity='INFO';workbook=$d.workbook;worksheet=$n.source.sheet;sourceRow=$n.source.row;questionSetName=$d.questionSetName;name=$r.name;systemId=$r.recordId;jobAdType=$d.jobAdType;organization=$d.organization;criteriaResolution=$d.criteriaResolution;questionTitle=$n.questionTitle;questionId=$n.questionId;errorCategory=$n.category;reason=$n.message;action=$n.action;retainedSource=$n.retainedSource;suggestedCorrection=$(if($n.category -eq 'INACTIVE_ORG_OVERLAP'){'Keep inactive until assignment overlap is resolved.'}elseif($n.category -eq 'QUESTION_SKIPPED'){'Select a question to include this row on a future run.'}else{'Keep one exact assignment row when reprocessing.'});creationStatus=$d.creationStatus;verificationStatus=$d.verificationStatus;activationStatus=$d.activationStatus})}}
    return $rows.ToArray()
}
function Export-SRSafeCsv($Rows){
    $safeRows=@($Rows|ForEach-Object{$entry=[ordered]@{};foreach($p in $_.PSObject.Properties){$v=$p.Value;if($null -eq $v){$v=''}elseif($v -isnot [string] -and $v -isnot [ValueType]){$v=ConvertTo-Json -InputObject $v -Depth 50 -Compress};$v=[string]$v;if($v -match '^\s*[=+@-]'){$v="'"+$v};$entry[$p.Name]=$v};[pscustomobject]$entry})
    if(!$safeRows.Count){return '"status"'+[Environment]::NewLine+'"NO_ERRORS"'}
    return (@($safeRows|ConvertTo-Csv -NoTypeInformation) -join [Environment]::NewLine)
}

function Get-SRReport([string]$Directory,$Frame) {
    $file=Join-Path $Directory 'report.json'
    if(Test-Path -LiteralPath $file){$report=Get-Content -LiteralPath $file -Raw -Encoding UTF8|ConvertFrom-Json;$journal=Join-Path $Directory 'journal.jsonl';if(Test-Path -LiteralPath $journal){$byKey=@{};foreach($record in $report.records){$byKey[$record.key]=$record};$stream=[IO.File]::Open($journal,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite);try{$offset=if($report.journalBytes){[long]$report.journalBytes}else{0};[void]$stream.Seek($offset,[IO.SeekOrigin]::Begin);$reader=New-Object IO.StreamReader($stream,[Text.Encoding]::UTF8);while(!$reader.EndOfStream){$line=$reader.ReadLine();if(!$line.Trim()){continue};$event=$line|ConvertFrom-Json;if($event.event -eq 'OUTCOME' -and $byKey.ContainsKey($event.outcome.key)){Merge-SROutcome $byKey[$event.outcome.key] $event.outcome}};Set-SRProperty $report 'journalBytes' $stream.Length}finally{$stream.Dispose()}};return $report}
    if(!$Frame.plan){$Frame=Expand-SRContext $Frame}
    $records=@();foreach($op in $Frame.plan.ops){$records+= [pscustomobject]@{key=$op.key;module=$op.module;name=$op.name;operation=$op.operation;source=$op.object.source;status=if($op.status -eq 'READY'){'PENDING'}else{$op.status};code=$op.code;message=$op.message;recordId='';elapsedMs=0;details=$op.report;original=$op.object.data;normalized=@{mappingDecisions=$op.object.decisions;type=$op.object.type;inputSize=$op.object.inputSize;selection=$op.object.selection;currency=$op.object.currency;answers=$op.object.answers;diversity=$op.object.diversity;expected=$op.expected}}}
    return [pscustomobject]@{workbook=$Frame.plan.workbookName;runId=$Frame.runId;mode=$Frame.settings.mode;startedAt=$Frame.startedAt;updatedAt=[DateTime]::UtcNow.ToString('o');finishedAt=$null;total=$records.Count;records=$records;issues=$Frame.plan.issues;journalBytes=0}
}
function Write-SRReport($Frame,$Outcome,[string]$DashboardTemplate,[switch]$Final) {
    if(!$Final -and $Frame.cursor % 20 -ne 0 -and !$Outcome.halt -and !$Outcome.code){return}
    $report=Get-SRReport $Frame.runDir $Frame
    if($Outcome){$record=@($report.records|Where-Object{$_.key -eq $Outcome.key});if($record.Count -ne 1){throw 'Outcome identity does not match exactly one report record.'};Merge-SROutcome $record[0] $Outcome}
    Set-SRProperty $report 'summary' (Get-SRSummary $report.records)
    $errorRows=@(Get-SRErrorRows $report.records)
    foreach($issue in @($report.issues|Where-Object{$_.code -in @('DUPLICATE_HEADER','UNRECOGNIZED_WORKSHEET','SET_GROUP_REVIEW','ORPHAN_ANSWERS')})){$errorRows+= [pscustomobject]@{severity='ERROR';workbook=$report.workbook;worksheet=$issue.source.sheet;sourceRow=$issue.source.row;questionSetName='';systemId='';errorCategory=$issue.code;reason=$issue.message;action='SKIP_UNRESOLVED_TABLE_OR_ROW';suggestedCorrection='Correct the indicated table heading/grouping and run Analyze again.'}}
    $report.summary.validationFailures+=@($report.issues|Where-Object{$_.code -in @('DUPLICATE_HEADER','UNRECOGNIZED_WORKSHEET','SET_GROUP_REVIEW','ORPHAN_ANSWERS')}).Count
    Set-SRProperty $report 'errors' $errorRows
    $report.updatedAt=[DateTime]::UtcNow.ToString('o');if($Final){$report.finishedAt=$report.updatedAt}
    Write-SRAtomic (Join-Path $Frame.runDir 'report.json') (ConvertTo-Json -InputObject $report -Depth 100 -Compress)
    if($Final -or ($Frame.cursor % 20 -eq 0) -or $Outcome.halt -or $Outcome.code){
        $rows=@($report.records|ForEach-Object{[pscustomobject]@{module=$_.module;name=$_.name;operation=$_.operation;status=$_.status;code=$_.code;message=$_.message;recordId=$_.recordId;workbook=$_.details.workbook;worksheet=$_.source.sheet;sourceRow=$_.source.row;details=$_.details}})
        Write-SRAtomic (Join-Path $Frame.runDir 'report.csv') (Export-SRSafeCsv $rows)
        Write-SRAtomic (Join-Path $Frame.runDir 'execution.json') (ConvertTo-Json -InputObject $report -Depth 100 -Compress)
        Write-SRAtomic (Join-Path $Frame.runDir 'execution.csv') (Export-SRSafeCsv $rows)
        Write-SRAtomic (Join-Path $Frame.runDir 'errors.json') (ConvertTo-Json -InputObject @($report.errors) -Depth 100 -Compress)
        Write-SRAtomic (Join-Path $Frame.runDir 'errors.csv') (Export-SRSafeCsv @($report.errors))
        $html=$DashboardTemplate.Replace('__SR_DATA_B64__',(ConvertTo-SRB64 $report))
        Write-SRAtomic (Join-Path $Frame.runDir 'dashboard.html') $html
    }
}
# Called only under admission.guard. A timeout alone cannot settle a write.
function Retire-SRIdleOwner($Owner,[string]$Path) {
    $id=[string]$Owner.runId
    if($id -cnotmatch '^\d{8}_\d{6}_[a-fA-F0-9]{8}$' -or !$Owner.heartbeatUtc){throw "Cannot verify tenant lock owner '$id'. No write dispatched."}
    $run=Join-Path (Join-Path $env:LOCALAPPDATA 'SR_Universal\Runs') $id
    $cp=Join-Path $run 'checkpoint.json'
    $log=Join-Path $run 'journal.jsonl'
    $now=[DateTime]::UtcNow
    if(($now-(ConvertTo-SRUtc $Owner.heartbeatUtc)).TotalSeconds -le 120){throw "Run $id was active in the last 120 seconds. Wait for it to finish. No new write dispatched."}
    try {
        if($Owner.runDir -ine $run -or !(Test-Path -LiteralPath $cp -PathType Leaf) -or !(Test-Path -LiteralPath $log -PathType Leaf)){throw 'Missing or inconsistent run files.'}
        foreach($file in @($cp,$log)){
            if(($now-(Get-Item -LiteralPath $file).LastWriteTimeUtc).TotalSeconds -le 120){throw 'Recent run activity. Wait 120 seconds after the last activity.'}
        }
        $state=Get-Content -LiteralPath $cp -Raw -Encoding UTF8|ConvertFrom-Json -ErrorAction Stop
        if($state.runId -cne $id -or $state.runDir -ine $run -or $state.phase -notin @('APPROVAL','EXECUTE','COMPLETE') -or ($state.workerId -and $state.workerId -cne $Owner.workerId)){throw 'Inconsistent checkpoint identity or phase.'}
        if($state.reconcile -or @($state.trace|Where-Object{$_.request.write}).Count){throw 'Checkpoint contains a pending write or reconciliation.'}
        $started=$false;$pending=$false;$cursor=-1
        foreach($line in [IO.File]::ReadLines($log)){
            if([string]::IsNullOrWhiteSpace($line)){continue}
            $entry=ConvertFrom-Json -InputObject $line -ErrorAction Stop
            if(!$started){
                if($entry.event -cne 'RUN_STARTED' -or !$entry.settings -or $entry.settings.tenantId -cne $state.settings.tenantId){throw 'Run header mismatch.'}
                $started=$true
                continue
            }
            switch($entry.event){
                'WRITE_INTENT' {
                    if($null -eq $entry.cursor -or ($pending -and $cursor -ne $entry.cursor)){throw 'Unsettled write cursor.'}
                    $pending=$true;$cursor=$entry.cursor
                }
                'REQUEST_RECEIPT' {if($entry.write -and !$pending){throw 'Missing write intent.'}}
                'OUTCOME' {
                    $result=$entry.outcome
                    if(!$result.status -or ($result.halt -and ($pending -or $result.status -ne "VALIDATION_FAILED")) -or $result.status -eq 'WRITE_UNCONFIRMED'){throw "Unresolved outcome $($result.status)."}
                    if($pending){
                        if($result.status -notin @('CREATED_VERIFIED','UPDATED_VERIFIED','RECONCILED_VERIFIED','CREATED_INACTIVE') -or !$result.recordId -or $null -eq $state.cursor -or $state.cursor -le $cursor){throw 'A save lacks verified completion.'}
                        $pending=$false
                    }
                }
                'RESUME' {if($entry.reconcile){$pending=$true}}
                'ERROR' {}
                'BATCH_APPROVED' {}
                default {throw 'Unknown journal entry.'}
            }
        }
        if(!$started -or $pending){throw 'Incomplete journal or unresolved write.'}
        # Fence a paused worker even after the replacement run finishes.
        Write-SRAtomic (Join-Path $run 'retired.flag') $now.ToString('o')
        [IO.File]::Move($Path,($Path+'.'+$id+'.retired'))
    }catch{throw "Run $id still blocks execution. $($_.Exception.Message) Check the prior run before resuming $cp"}
}
function Enter-SRTenantLock($Frame) {
    if(!$Frame.workerId){Set-SRProperty $Frame 'workerId' ([Guid]::NewGuid().ToString('N'))}
    $dir=Join-Path $env:LOCALAPPDATA 'SR_Universal\Locks';[void][IO.Directory]::CreateDirectory($dir)
    $name=([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($(if($Frame.settings.tenantId){$Frame.settings.tenantId}elseif($Frame.settings.target.kind -eq 'VISIBLE_TEST_LABEL'){'NO_ID_TEST_ENVIRONMENT'}else{throw 'Target identity is missing; no execution lock can be acquired.'}))))).Replace('-','')+'.json';$path=Join-Path $dir $name
    $guard=[IO.File]::Open((Join-Path $dir 'admission.guard'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
    try {
        if(Test-Path -LiteralPath (Join-Path $Frame.runDir 'retired.flag')){throw 'This idle run was retired. Start fresh with the workbook.'}
        $noId=!$Frame.settings.tenantId
        foreach($other in Get-ChildItem -LiteralPath $dir -Filter '*.json'){
            $entry=Get-Content -LiteralPath $other.FullName -Raw -Encoding UTF8|ConvertFrom-Json
            if($entry.runId -ne $Frame.runId -and ($other.FullName -ieq $path -or $noId -or $entry.identityMode -eq 'VISIBLE_TEST_LABEL')){
                Retire-SRIdleOwner $entry $other.FullName
            }
        }
        if(Test-Path -LiteralPath $path){$owner=Get-Content -LiteralPath $path -Raw -Encoding UTF8|ConvertFrom-Json
            if($owner.runId -ne $Frame.runId){throw 'Tenant owner changed during recovery. No write dispatched.'}
            if($owner.workerId -ne $Frame.workerId){$stale=$owner.heartbeatUtc -and ([DateTime]::UtcNow-(ConvertTo-SRUtc $owner.heartbeatUtc)).TotalSeconds -gt 120
                if(!$stale -or !$Frame.resumeConfirmedStop){throw 'Another worker owns this run. Stop the prior PAD execution, wait 120 seconds after its last activity, and explicitly resume; no write was dispatched.'}
            }
        }
        Write-SRAtomic $path (ConvertTo-Json -InputObject @{runId=$Frame.runId;runDir=$Frame.runDir;workerId=$Frame.workerId;identityMode=if($Frame.settings.tenantId){'TENANT_ID'}else{'VISIBLE_TEST_LABEL'};heartbeatUtc=[DateTime]::UtcNow.ToString('o')} -Compress)
    }finally{$guard.Dispose()}
}
function Exit-SRTenantLock($Frame) {
    $dir=Join-Path $env:LOCALAPPDATA 'SR_Universal\Locks';if(!(Test-Path -LiteralPath $dir)){return}
    $guard=[IO.File]::Open((Join-Path $dir 'admission.guard'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
    try {
        foreach($file in Get-ChildItem -LiteralPath $dir -Filter '*.json'){$owner=Get-Content -LiteralPath $file.FullName -Raw|ConvertFrom-Json;if($owner.runId -eq $Frame.runId -and $owner.workerId -eq $Frame.workerId){Remove-Item -LiteralPath $file.FullName}}
    }finally{$guard.Dispose()}
}
function Read-SRDirectRequest($Stream,[string]$Authority,[string]$Route,[int]$MaxBytes=1048576) {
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
    if(![int]::TryParse([string]$headers['content-length'],[ref]$length) -or $length -lt 1 -or $length -gt $MaxBytes){return @{status=400}}
    $body=New-Object byte[] $length;$offset=0
    while($offset -lt $length){if($watch.Elapsed.TotalSeconds -gt 45){throw 'Request deadline exceeded.'};$n=$Stream.Read($body,$offset,$length-$offset);if($n -le 0){throw 'Incomplete request body.'};$offset+=$n}
    return @{status=200;method='POST';body=([Text.UTF8Encoding]::new($false,$true).GetString($body))}
}
function Send-SRDirectResponse($Stream,[int]$Status,[string]$Type,[string]$Body) {
    $bytes=[Text.Encoding]::UTF8.GetBytes($Body)
    $reason=switch($Status){200{'OK'} 400{'Bad Request'} 403{'Forbidden'} 404{'Not Found'} default{'Error'}}
    $headers="HTTP/1.1 $Status $reason`r`nContent-Type: $Type; charset=utf-8`r`nContent-Length: $($bytes.Length)`r`nConnection: close`r`nCache-Control: no-store`r`nReferrer-Policy: no-referrer`r`nX-Content-Type-Options: nosniff`r`nContent-Security-Policy: default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'`r`n`r`n"
    $h=[Text.Encoding]::ASCII.GetBytes($headers);$Stream.Write($h,0,$h.Length);$Stream.Write($bytes,0,$bytes.Length);$Stream.Flush()
}

function Show-SRResolution($Data){
    $listener=$null
    $page=@'
<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Resolve workbook references</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f1f5f8;color:#172f43;font:15px/1.45 system-ui}main,footer>div{max-width:940px;margin:auto;padding:16px}header{background:#173753;color:white;padding:20px}h1,h2,p{margin:4px 0 10px}h1{font-size:24px}h2{font-size:17px}article{background:white;border-radius:10px;border:1px solid #cddbe4;padding:16px;margin:12px 0}input,select,button{padding:10px;font:inherit;border:1px solid #a6bbc9;border-radius:6px;background:white;color:inherit;max-width:100%}input,select{width:100%;margin:4px 0}small{color:#39617c;overflow-wrap:anywhere}button{cursor:pointer}#apply{background:#006d71;color:white}footer{position:sticky;bottom:0;background:white;box-shadow:0 -2px 8px #18395218}footer>div{display:flex;gap:8px;align-items:center;flex-wrap:wrap}#status{flex:1}article:has(select:invalid){border-left:4px solid #b87500}
</style>
<header><h1>Resolve workbook references</h1><div id="target"></div></header>
<main><p>New screening sets use All for missing or blank organization fields. Existing selections are preserved on update. Correct unmatched values using the list for that field. Skip this question only omits that workbook row and its settings, including any knockout rule. Existing assignments stay in place. Empty sets and unresolved branches cannot be saved. A new question adds its workbook definition to the Create plan. Review any remembered choices. Nothing is saved to SmartRecruiters on this page.</p>
<button id="repeat">Copy choices to unanswered identical questions</button> <button id="skip">Skip unanswered questions only</button>
<div id="rows"></div></main><footer><div><span id="status" role="status"></span><button id="cancel">Cancel run</button><button id="apply">Review plan</button></div></footer>
<script>
const data=JSON.parse(new TextDecoder().decode(Uint8Array.from(atob('__DATA__'),c=>c.charCodeAt(0))));
const by=id=>document.getElementById(id), fields=[];let loading=true;
by('target').textContent=data.mode+' / '+data.target;
function el(tag,parent,text){const n=document.createElement(tag);n.textContent=text;parent.append(n);return n}
function progress(){if(loading)return;by('status').textContent=fields.filter(x=>!x.s.value).length+' unanswered / '+fields.filter(x=>x.s.value==='omit').length+' questions omitted / '+new Set(fields.filter(x=>x.s.value==='skip').map(x=>x.t.set)).size+' skipped items'}
for(const [n,t] of data.tasks.entries()){
 const a=el('article',by('rows'),'');el('small',a,t.sheet+' / Row '+t.row+' / '+t.set);el('h2',a,t.kind+' - '+t.title);
 if(t.workbookNames?.length)el('small',a,'Screening Questions worksheet / '+t.workbookNames.join(' / '));
 const search=el('input',a,'');search.placeholder='Search by name, wording, code or ID';search.setAttribute('aria-label',search.placeholder);
 const s=el('select',a,'');s.required=true;s.setAttribute('aria-label',t.title);
 const info=el('small',a,'');
 const opts=[];let expanded=false;
 function add(id,x,prefix){opts.push([id,prefix+x.name+' / '+(x.label||'')+' / '+(x.type||'')+' '+(x.id||'')])}
 if(t.options)t.options.forEach((x,i)=>add('org:'+i,x,''));
 else{
  t.allowCreate.forEach(i=>add('new:'+i,data.creates[i],'Create from row '+data.creates[i].row+' / '));
  for(const i of new Set([...t.existing,...t.suggestions]))add('live:'+i,data.catalog[i],t.existing.includes(i)?'In existing set / ':t.suggestions.includes(i)?'Suggested / ':'');
 }
 function expand(){
  if(expanded||t.options)return;
  expanded=true;
  const shown=new Set([...t.existing,...t.suggestions]);
  data.catalog.forEach((x,i)=>{if(!shown.has(i))add('live:'+i,x,'')});
  draw(s.value);
 }
 s.onfocus=expand;s.onpointerdown=expand;
 function draw(v){if(v?.startsWith('live:')&&!expanded&&!opts.some(x=>x[0]===v))expand();s.replaceChildren(new Option('Choose a record',''),...(t.kind==='Question'?[new Option('Skip this question only','omit')]:[]),new Option(t.kind==='Question'?'Skip entire set':'Skip entire item','skip'));
  const filter=search.value.toLowerCase();
  for(const [id,text] of opts)if(id===v||text.toLowerCase().includes(filter))s.add(new Option(text,id));
  s.value=v||'';info.textContent=s.value?s.selectedOptions[0].textContent:'';progress()}
 search.oninput=()=>{expand();draw(s.value)};s.onchange=()=>draw(s.value);
 fields.push({s,t,draw});draw(data.saved?.[n]);
}
loading=false;by('repeat').onclick=()=>{for(const x of fields)if(!x.s.value&&!x.t.options){const v=new Set(fields.filter(y=>!y.t.options&&x.t.title===y.t.title&&y.s.value.startsWith('live:')).map(y=>y.s.value));if(v.size===1)x.draw([...v][0])}};
by('skip').onclick=()=>fields.forEach(x=>{if(!x.s.value&&x.t.kind==='Question')x.draw('omit')});
async function send(cancel){
 const empty=fields.find(x=>!x.s.value);if(!cancel&&empty){empty.s.reportValidity();return}
 by('apply').disabled=by('cancel').disabled=true;
 try{const r=await fetch(location.pathname,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cancel,choices:fields.map(x=>x.s.value)})});
 if(!r.ok)throw Error('Selection rejected. Check the choices.');
 document.querySelector('main').hidden=true;by('status').textContent=cancel?'Run cancelled.':'Returned to PAD. Check the plan before approving.'}
 catch(e){by('status').textContent=e.message;by('apply').disabled=by('cancel').disabled=false}
}
by('apply').onclick=()=>send(false);by('cancel').onclick=()=>send(true);progress();
</script></html>
'@
    $json=ConvertTo-Json -InputObject $Data -Compress -Depth 20
    $html=$page.Replace('__DATA__',[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json)))
    try{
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
                    if($obj.choices -isnot [Array] -or $obj.choices.Count -ne $Data.tasks.Count){throw 'Missing choices.'}
                    foreach($v in $obj.choices){if($v -isnot [string] -or $v -cnotmatch '^(skip|omit|(new|live|org):[0-9]+)$'){throw 'Invalid selection.'}}
                }catch{
                    $message=ConvertTo-Json -InputObject @{ok=$false;message=$_.Exception.Message} -Compress
                    Send-SRDirectResponse $stream 400 'application/json' $message;continue
                }
                Send-SRDirectResponse $stream 200 'application/json' '{"ok":true}'
                return $obj
            }catch{
                if($stream){try{Send-SRDirectResponse $stream 400 'application/json' '{"ok":false,"message":"Incomplete or invalid request."}'}catch{}}
            }finally{if($stream){$stream.Dispose()};$client.Close()}
        }
        return $null
    }finally{if($listener){$listener.Stop()}}
}

function Invoke-SRProcessTick([string]$TickB64,[string]$DashboardTemplate) {
    $tick=ConvertFrom-SRB64 $TickB64;$frame=$tick.frame;$dir=$frame.runDir
    $now=[DateTime]::UtcNow.ToString('o')
    if($tick.kind -eq 'NEED_CONTEXT'){return @{status='CONTINUE';frameB64=(ConvertTo-SRB64 (Expand-SRContext $frame))}}
    if($frame.settings.publicApi){
        $disk=Get-Content -LiteralPath (Join-Path $dir 'checkpoint.json') -Raw -Encoding UTF8|ConvertFrom-Json
        if($disk.runId -cne $frame.runId -or $disk.cursor -ne $frame.cursor -or (ConvertTo-Json -InputObject $disk.settings -Depth 30 -Compress) -cne (ConvertTo-Json -InputObject $frame.settings -Depth 30 -Compress)){throw 'Public API run settings differ from the saved checkpoint.'}
        if($disk.phase -eq 'EXECUTE' -and ($frame.phase -ne 'EXECUTE' -or $disk.approvedFingerprint -cne $frame.approvedFingerprint)){throw 'Public API approval differs from the saved checkpoint.'}
    }
    if($tick.kind -eq 'APPROVAL'){Save-SRContext $frame;Save-SRCheckpoint $frame}
    if($frame.phase -eq 'EXECUTE'){Enter-SRTenantLock $frame}
    switch($tick.kind){
        'REQUEST' {
            if($tick.request.write){Enter-SRTenantLock $frame;Add-SRJournal $dir @{at=$now;event='WRITE_INTENT';cursor=$frame.cursor;request=$tick.request}}
            $entry=[pscustomobject]@{request=$tick.request;response=$null;nonce=[Guid]::NewGuid().ToString('N')};$frame.trace=@($frame.trace)+@($entry)
            Save-SRCheckpoint $frame
            if($tick.request.transport -ceq 'public'){
                $response=Invoke-SRPublicPending $frame $tick.request
                return Invoke-SRCompleteRequest (ConvertTo-SRB64 (Get-SRCompact $frame)) (ConvertTo-SRB64 $response)
            }
            return @{status='REQUEST';transport=$tick.request.transport;requestB64=(ConvertTo-SRB64 $tick.request);frameB64=(ConvertTo-SRB64 (Get-SRCompact $frame));runId=$frame.runId;objectKey=if($frame.objectKey){$frame.objectKey}elseif($frame.plan){$frame.plan.ops[$frame.cursor].key}else{'discovery'}}
        }
        'APPROVAL' {
            if($frame.phase -eq 'RESOLVE'){
                $data=$frame.resolution
                $identity=ConvertTo-Json -InputObject @($frame.settings.tenantId,$frame.settings.target.label,$data.book,$data.tasks,$data.catalog,$data.creates) -Depth 20 -Compress
                $key=([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($identity)))).Replace('-','')
                $cache=Join-Path (Split-Path $dir -Parent) ('choices-'+$key+'.json')
                if(Test-Path -LiteralPath $cache){
                    try{$old=Get-Content -LiteralPath $cache -Raw -Encoding UTF8|ConvertFrom-Json;Set-SRProperty $data 'saved' @($old.choices)}catch{}
                }
                $decision=Show-SRResolution $data
                if(!$decision){if($frame.settings.publicApi){Remove-SRPublicCredential $frame};return @{status='CANCELLED';message='Resolution cancelled or timed out. No writes.';runDir=$dir}}
                Set-SRProperty $frame 'choices' @($decision.choices)
                $remember=@($decision.choices|ForEach-Object{if($_ -cmatch '^live:'){$_}else{''}})
                Write-SRAtomic $cache (ConvertTo-Json -InputObject @{choices=$remember} -Compress)
                Save-SRContext $frame
                Save-SRCheckpoint $frame
                Write-SRAtomic (Join-Path $dir 'transport-context-required.flag') $frame.runId
                return @{status='CONTINUE';frameB64='';runDir=$dir}
            }
            Write-SRReport $frame $null $DashboardTemplate
            $planFile=Join-Path $dir 'plan.json';Write-SRAtomic $planFile (ConvertTo-Json -InputObject $frame.plan -Depth 100)
            Start-Process -FilePath (Join-Path $dir 'dashboard.html')|Out-Null
            if($frame.settings.mode -eq 'Analyze' -or @($frame.plan.ops|Where-Object{$_.status -eq 'READY'}).Count -eq 0){$frame.phase='COMPLETE';if($frame.settings.publicApi){Remove-SRPublicCredential $frame};Write-SRReport $frame $null $DashboardTemplate -Final;Save-SRCheckpoint $frame
                $summaryStatus=if($frame.settings.mode -eq 'Analyze'){'ANALYSIS ONLY - no writes'}else{'NO WRITES - no eligible operations'}
                $counts=($frame.plan.ops|Group-Object status|ForEach-Object{$_.Name+' '+$_.Count}) -join ', '
                return @{status=($summaryStatus+' / '+$counts);runDir=$dir}
            }
            Add-Type -AssemblyName System.Windows.Forms
            $counts=($frame.plan.ops|Group-Object status|ForEach-Object{$_.Name+': '+$_.Count}) -join [Environment]::NewLine
            $message='Review dashboard and plan.json before approval.'+[Environment]::NewLine+'Target: '+$(if($frame.settings.target.label){$frame.settings.target.label}else{$frame.settings.tenantId})+[Environment]::NewLine+'Mode: '+$frame.settings.mode+[Environment]::NewLine+$counts+[Environment]::NewLine+'Approve this complete batch, including activation of sets explicitly marked Active = Yes after inactive readback?' 
            $drafts=@($frame.plan.ops|Where-Object{$_.module -eq 'question_sets' -and $_.status -eq 'READY' -and $_.notices.category -contains 'INACTIVE_ORG_OVERLAP'})
            if($drafts.Count){$message+=[Environment]::NewLine+'Overlapping sets to save INACTIVE only: '+$drafts.Count}
            $defaults=@($frame.plan.ops|Where-Object{$_.module -eq 'question_sets' -and $_.status -eq 'READY'}|ForEach-Object{$_.object.decisions}|Where-Object{$_.action -eq 'DEFAULT_ALL'}|ForEach-Object{$_.col.Substring(4)}|Sort-Object -Unique)
            if($defaults.Count){$message+=[Environment]::NewLine+'New sets use All where blank or absent for these fields: '+($defaults -join ', ')}
            if(@($frame.plan.ops|Where-Object{$_.module -eq 'access_groups' -and $_.status -eq 'READY'}).Count -gt 0){$message+=[Environment]::NewLine+[Environment]::NewLine+'Access Groups: actual restricted-group creation or update, using independently retrieved complete criteria. Existing access criteria may change. No unrestricted groups or automatic retry of uncertain saves. Approve these exact changes?'}
            if(@($frame.plan.ops|Where-Object{$_.module -eq 'communication_templates' -and $_.status -eq 'READY'}).Count -gt 0){$message+=[Environment]::NewLine+[Environment]::NewLine+'Communication Templates: actual generic single-language email template creation, not sending email. Verify exact subject, body and organization criteria. No template update or automatic retry.'}
            if([Windows.Forms.MessageBox]::Show($message,'Approve actual configuration writes','YesNo') -ne 'Yes'){if($frame.settings.publicApi){Remove-SRPublicCredential $frame};return @{status='CANCELLED';runDir=$dir}}
            Enter-SRTenantLock $frame;$frame.approvedFingerprint=$frame.plan.fingerprint;$frame.phase='EXECUTE';$frame.cursor=0;$frame.trace=@();$frame.reconcile=$false
            $frame|Add-Member -NotePropertyName objectStartedAt -NotePropertyValue ([DateTime]::UtcNow.ToString('o')) -Force
            Add-SRJournal $dir @{at=$now;event='BATCH_APPROVED';fingerprint=$frame.plan.fingerprint;tenant=$frame.settings.tenantId}
        }
        'OUTCOME' {
            $out=$tick.outcome;if($frame.objectStartedAt){$out|Add-Member -NotePropertyName elapsedMs -NotePropertyValue (([DateTime]::UtcNow-(ConvertTo-SRUtc $frame.objectStartedAt)).TotalMilliseconds) -Force};Add-SRJournal $dir @{at=$now;event='OUTCOME';outcome=$out}
            Write-SRReport $frame $out $DashboardTemplate
            if($out.halt -or $out.status -eq 'WRITE_UNCONFIRMED'){Save-SRCheckpoint $frame;if($frame.settings.publicApi){Remove-SRPublicCredential $frame};return @{status='HALTED';message=$out.message;runDir=$dir}}
            if($out.record -and $out.status -in @('CREATED_VERIFIED','UPDATED_VERIFIED','RECONCILED_VERIFIED') -and $out.module -in @('screening_questions','job_specific_questions')){Add-Content -LiteralPath (Join-Path $dir 'verified-questions.jsonl') -Value (ConvertTo-Json -InputObject $out.record -Depth 50 -Compress) -Encoding UTF8;if($frame.inventory){$frame.inventory.questions=@($frame.inventory.questions|Where-Object{$_.id -ne $out.recordId})+@($out.record)}}
            $frame.cursor++;$frame.trace=@();$frame.reconcile=$false;$frame|Add-Member -NotePropertyName objectStartedAt -NotePropertyValue ([DateTime]::UtcNow.ToString('o')) -Force
        }
        'COMPLETE' {$frame.phase='COMPLETE';if($frame.settings.publicApi){Remove-SRPublicCredential $frame};Write-SRReport $frame $null $DashboardTemplate -Final;Save-SRCheckpoint $frame;Exit-SRTenantLock $frame;return @{status='COMPLETE';runDir=$dir}}
        default {
            Add-SRJournal $dir @{at=$now;event='ERROR';error=$tick.error}
            if($frame.phase -eq 'EXECUTE'){$full=Expand-SRContext $frame;$op=@($full.plan.ops)[$frame.cursor];if($op){$hadWrite=@($frame.trace|Where-Object{$_.request.write}).Count -gt 0;$out=@{key=$op.key;module=$op.module;name=$op.name;status=if($hadWrite){'WRITE_UNCONFIRMED'}else{'VALIDATION_FAILED'};code=$tick.error.code;message=$tick.error.message;halt=$true};Add-SRJournal $dir @{at=$now;event='OUTCOME';outcome=$out};Write-SRReport $frame $out $DashboardTemplate;Save-SRCheckpoint $frame}}
            if($frame.settings.publicApi){Remove-SRPublicCredential $frame};return @{status='HALTED';message=$tick.error.message;runDir=$dir}
        }
    }
    Save-SRCheckpoint $frame
    return @{status='CONTINUE';frameB64=(ConvertTo-SRB64 (Get-SRCompact $frame));runDir=$dir}
}
function Invoke-SRCompleteRequest([string]$FrameB64,[string]$ResponseB64) {
    $frame=ConvertFrom-SRB64 $FrameB64;$response=ConvertFrom-SRB64 $ResponseB64;$last=@($frame.trace)[-1]
    if($frame.phase -eq 'EXECUTE'){Enter-SRTenantLock $frame}
    $guard=[IO.File]::Open((Join-Path $frame.runDir 'checkpoint.guard'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
    try {
    $disk=Get-Content -LiteralPath (Join-Path $frame.runDir 'checkpoint.json') -Raw|ConvertFrom-Json;$pending=@($disk.trace)[-1];if($disk.cursor -ne $frame.cursor -or $pending.nonce -ne $last.nonce -or $null -ne $pending.response){throw 'Stale or already consumed request receipt. No state overwritten.'}
    if($null -ne $last.response){throw 'Refusing to overwrite an existing request receipt.'};$last.response=$response
    Add-SRJournal $frame.runDir @{at=[DateTime]::UtcNow.ToString('o');event='REQUEST_RECEIPT';tag=$last.request.tag;http=$response.status;write=$last.request.write}
    Save-SRCheckpoint $frame
    return @{status='CONTINUE';frameB64=(ConvertTo-SRB64 (Get-SRCompact $frame))}
    }finally{$guard.Dispose()}
}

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
