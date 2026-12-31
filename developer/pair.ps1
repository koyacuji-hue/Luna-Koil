param([ValidatePattern('^[A-Z0-9]{1,20}$')][string]$Marker)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,System.Windows.Forms
$forms=@()
try {
    foreach($i in 1,2) {
        $form=New-Object Windows.Forms.Form
        $form.ShowInTaskbar=$false
        $form.StartPosition='Manual'
        $form.Location=[Drawing.Point]::new(-10000,-10000)
        $form.Text="Luna private $i"
        $box=New-Object Windows.Forms.TextBox
        $box.Name="Editor$i"
        $form.Controls.Add($box)
        $forms+=$form
        $null=$form.Handle
        $null=$box.Handle
    }
    foreach($form in $forms) {
        $root=[Windows.Automation.AutomationElement]::FromHandle($form.Handle)
        $child=[Windows.Automation.AutomationElement]::FromHandle($form.Controls[0].Handle)
        $parent=[Windows.Automation.TreeWalker]::RawViewWalker.GetParent($child)
        if($parent.Current.NativeWindowHandle -ne $form.Handle.ToInt32() -or $child.Current.ProcessId -ne $PID -or $root.Current.ProcessId -ne $PID -or $child.Current.ClassName -notlike 'WindowsForms*.EDIT.*' -or $child.Current.NativeWindowHandle -ne $form.Controls[0].Handle.ToInt32()){throw 'Wrong hierarchy'}
        if($form.Controls[0].Text -ne ''){throw 'Unexpected editor state'}
        $form.Controls[0].Text=$Marker
        if($child.Current.ProcessId -ne $PID -or $child.Current.NativeWindowHandle -ne $form.Controls[0].Handle.ToInt32() -or $form.Controls[0].Text -cne $Marker){throw 'Readback failed'}
    }
    Write-Output 'UIA 2 verified'
} finally {
    foreach($form in $forms){$form.Dispose()}
}
