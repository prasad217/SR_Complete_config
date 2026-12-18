# Copies a complete page as plain Unicode clipboard text. Does not import, run or change a flow.
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms;Add-Type -AssemblyName System.Drawing
$root=$PSScriptRoot;$pages=@('WorkbookReader','LibraryLookupEngine','DispatchRequest','ReportEngine','MAIN')
$f=New-Object Windows.Forms.Form;$f.Text='Copy complete PAD page';$f.Size=New-Object Drawing.Size(650,330);$f.StartPosition='CenterScreen'
$label=New-Object Windows.Forms.Label;$label.SetBounds(20,20,590,95);$label.Text='Create ONE classic PAD flow with Power Fx disabled. Create WorkbookReader, LibraryLookupEngine, DispatchRequest and ReportEngine subflows. Select a page below and copy it. Click the matching PAD action canvas and press Ctrl+V. Paste Main last. This helper does not run the automation.';$f.Controls.Add($label)
$choice=New-Object Windows.Forms.ComboBox;$choice.DropDownStyle='DropDownList';$choice.SetBounds(20,125,590,28);[void]$choice.Items.AddRange($pages);$choice.SelectedIndex=0;$f.Controls.Add($choice)
$status=New-Object Windows.Forms.Label;$status.SetBounds(20,210,590,60);$f.Controls.Add($status)
$copy=New-Object Windows.Forms.Button;$copy.Text='Copy entire selected page';$copy.SetBounds(20,165,260,32);$f.Controls.Add($copy)
$copy.Add_Click({try{$path=Join-Path $root ('pad/'+[string]$choice.SelectedItem+'.txt');$text=[IO.File]::ReadAllText($path,[Text.Encoding]::UTF8).TrimStart([char]0xFEFF);if(!$text.Trim()){throw 'Page is empty.'};[Windows.Forms.Clipboard]::Clear();[Windows.Forms.Clipboard]::SetText($text,[Windows.Forms.TextDataFormat]::UnicodeText);$status.Text='Copied '+$choice.SelectedItem+' ('+$text.Length+' characters). Paste on the matching PAD action canvas, not inside a script editor.'}catch{$status.Text=$_.Exception.Message}})
try{[void]$f.ShowDialog()}finally{$f.Dispose()}
