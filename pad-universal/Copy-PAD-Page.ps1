# Copies action text only. It does not import or execute a flow.
$ErrorActionPreference='Stop'
if([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA'){throw 'Open Windows PowerShell in STA mode, then run the helper. Do not change company execution policies.'}
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$root=$PSScriptRoot
$pages=@('00_PowerShellSmoke','WorkbookReader','LibraryLookupEngine','DispatchRequest','ReportEngine','MAIN')
$f=New-Object Windows.Forms.Form
$f.Text='SR v1.3.3 - copy PAD page'
$f.Size=New-Object Drawing.Size(760,410)
$f.StartPosition='CenterScreen'
$label=New-Object Windows.Forms.Label
$label.SetBounds(20,20,695,100)
$label.Text='Start with the smoke test in an empty classic flow (Power Fx off). Install the supplied runtime folder before using Compact pages. Copy each whole page to its matching blank subflow action canvas. Paste Main last. If even the smoke test fails, create the action natively and follow docs/NATIVE_EDITOR_INSTALL.md.'
$f.Controls.Add($label)
$variant=New-Object Windows.Forms.ComboBox
$variant.DropDownStyle='DropDownList';$variant.SetBounds(20,125,695,28)
[void]$variant.Items.AddRange(@('Compact (recommended, local verified runtime)','Embedded (larger, no runtime folder)'))
$variant.SelectedIndex=0;$f.Controls.Add($variant)
$choice=New-Object Windows.Forms.ComboBox
$choice.DropDownStyle='DropDownList';$choice.SetBounds(20,160,695,28)
[void]$choice.Items.AddRange($pages);$choice.SelectedIndex=0;$f.Controls.Add($choice)
$status=New-Object Windows.Forms.Label
$status.SetBounds(20,240,695,120);$f.Controls.Add($status)
$copy=New-Object Windows.Forms.Button
$copy.Text='Copy entire selected page';$copy.SetBounds(20,200,275,32);$f.Controls.Add($copy)
$copy.Add_Click({
 try{
  $name=[string]$choice.SelectedItem
  $folder=if($variant.SelectedIndex -eq 0){'pad-compact'}else{'pad'}
  $path=if($name -eq '00_PowerShellSmoke'){Join-Path $root '00_PowerShellSmoke.txt'}else{Join-Path (Join-Path $root $folder) ($name+'.txt')}
  $text=[IO.File]::ReadAllText($path,[Text.Encoding]::UTF8).TrimStart([char]0xFEFF)
  if(!$text.Trim()){throw 'Page is empty.'}
  if($text -notmatch '# \[ControlRepository\]\[PowerAutomateDesktop\]'){throw 'Page is incomplete: ControlRepository footer missing.'}
  $data=New-Object Windows.Forms.DataObject
  $data.SetData([Windows.Forms.DataFormats]::UnicodeText,$false,$text)
  [Windows.Forms.Clipboard]::SetDataObject($data,$true,10,100)
  $actual=[Windows.Forms.Clipboard]::GetText([Windows.Forms.TextDataFormat]::UnicodeText)
  if(![string]::Equals($text,$actual,[StringComparison]::Ordinal)){throw 'Clipboard readback differs; do not paste. Use the native editor instructions or ask IT about clipboard policies.'}
  $status.Text='Clipboard readback MATCHED ('+$text.Length+' characters). Click the matching empty PAD action canvas and press Ctrl+V. A matching clipboard does not prove PAD accepted the action schema.'
 }catch{$status.Text=$_.Exception.Message}
})
try{[void]$f.ShowDialog()}finally{$f.Dispose()}
