#requires -Version 5.1
param([Parameter(Mandatory=$true)][string]$Sdk)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Security
$env:PATH = "$Sdk;$env:PATH"
Add-Type -Path "$Sdk\Microsoft.Web.WebView2.Core.dll"
Add-Type -Path "$Sdk\Microsoft.Web.WebView2.WinForms.dll"
[Windows.Forms.Application]::EnableVisualStyles()

$form = New-Object Windows.Forms.Form
$form.Text = 'NetEase Free Likes   |   https://music.163.com'
$form.StartPosition = 'CenterScreen'
$form.Width = 1180
$form.Height = 800
$browser = New-Object Microsoft.Web.WebView2.WinForms.WebView2
$props = New-Object Microsoft.Web.WebView2.WinForms.CoreWebView2CreationProperties
$props.UserDataFolder = Join-Path (Split-Path -Parent $Sdk) 'WebView'
$props.IsInPrivateModeEnabled = $true
$browser.CreationProperties = $props
$browser.Dock = 'Fill'
$form.Controls.Add($browser)
$timer = New-Object Windows.Forms.Timer
$timer.Interval = 1000
$script:query = $null
$script:result = $null
$timer.Add_Tick({
    if (-not $browser.CoreWebView2) { return }
    if ($null -eq $script:query) {
        $script:query = $browser.CoreWebView2.CookieManager.GetCookiesAsync('https://music.163.com/')
        return
    }
    if (-not $script:query.IsCompleted) { return }
    $values = @{}
    foreach ($item in $script:query.GetAwaiter().GetResult()) {
        if ($item.Name -in @('MUSIC_U', '__csrf', 'NMTID')) { $values[$item.Name] = $item.Value }
    }
    $script:query = $null
    if ($values['MUSIC_U']) {
        $timer.Stop()
        $bytes = [Text.Encoding]::UTF8.GetBytes(($values | ConvertTo-Json -Compress))
        $encrypted = [Security.Cryptography.ProtectedData]::Protect($bytes, $null, 'CurrentUser')
        $script:result = [Convert]::ToBase64String($encrypted)
        $form.Close()
    }
})
$browser.add_CoreWebView2InitializationCompleted({
    param($sender, $eventArgs)
    if (-not $eventArgs.IsSuccess) { $form.Close(); return }
    $timer.Start()
})
$browser.Source = [Uri]'https://music.163.com/#/login'
try { [void]$form.ShowDialog() }
finally { $timer.Dispose(); $form.Dispose() }
if ($script:result) { [Console]::WriteLine($script:result) }
