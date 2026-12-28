#requires -Version 5.1
<#
.SYNOPSIS
Installs, inspects, or removes this user's free-likes task.
.EXAMPLE
.\schedule.ps1 install -ValidateOnly
.EXAMPLE
.\schedule.ps1 install -PythonPath 'C:\Python 310\pythonw.exe'
.NOTES
ValidateOnly prints the definition without contacting Task Scheduler.
Run install from the Python environment used by sync.py. No elevation needed.
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet('install', 'status', 'remove')]
    [string]$Command = 'status',
    [string]$PythonPath,
    [switch]$ValidateOnly
)

$ErrorActionPreference = 'Stop'

function Get-PythonWindowless {
    param([string]$ExplicitPath)
    if ($ExplicitPath) {
        if (-not [IO.Path]::IsPathRooted($ExplicitPath) -or
            [IO.Path]::GetFileName($ExplicitPath) -ine 'pythonw.exe') {
            throw 'PythonPath must be an absolute path to pythonw.exe.'
        }
        $windowless = (Get-Item -LiteralPath $ExplicitPath).FullName
        $console = Join-Path (Split-Path -Parent $windowless) 'python.exe'
    } else {
        $console = (Get-Command python.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
    }
    $probe = & $console -B -c "import json,sys; print(json.dumps({'exe':sys.executable,'version':list(sys.version_info[:2])}))"
    if ($LASTEXITCODE -ne 0) { throw 'Python executable probe failed.' }
    $info = ($probe -join "`n") | ConvertFrom-Json
    if ($info.version[0] -ne 3 -or $info.version[1] -lt 10) {
        throw 'Python 3.10 or newer (Python 3) is required.'
    }
    if (-not [IO.Path]::IsPathRooted([string]$info.exe)) {
        throw 'Python did not return an absolute executable path.'
    }
    $resolved = Join-Path (Split-Path -Parent ([string]$info.exe)) 'pythonw.exe'
    $resolved = (Get-Item -LiteralPath $resolved).FullName
    if ($ExplicitPath -and $resolved -ine $windowless) {
        throw 'Explicit pythonw.exe does not match the probed Python installation.'
    }
    return $resolved
}

function Assert-OwnedTask {
    param($Task)
    $actions = @($Task.Actions)
    $principalSid = $Task.Principal.UserId
    if ($principalSid -notmatch '^S-1-') {
        $account = New-Object System.Security.Principal.NTAccount($principalSid)
        $principalSid = $account.Translate([System.Security.Principal.SecurityIdentifier]).Value
    }
    if ($actions.Count -ne 1 -or
        $principalSid -ne $userSid -or
        $Task.Principal.LogonType -ne 'Interactive' -or
        $Task.Principal.RunLevel -ne 'Limited' -or
        -not [IO.Path]::IsPathRooted([string]$actions[0].Execute) -or
        [IO.Path]::GetFileName([string]$actions[0].Execute) -ine 'pythonw.exe' -or
        $actions[0].Arguments -cne $arguments -or
        $actions[0].WorkingDirectory -ine $repoPath) {
        throw 'Task name is occupied by a nonmatching task; refusing to change it.'
    }
}

if ($ValidateOnly -and $Command -ne 'install') {
    throw 'ValidateOnly is supported with install only.'
}
if ($PythonPath -and $Command -ne 'install') {
    throw 'PythonPath is supported with install only.'
}

$scriptPath = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'sync.py'))
$repoPath = $PSScriptRoot
$userSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$arguments = '"' + $scriptPath + '" --sync'
$hasher = [Security.Cryptography.SHA256]::Create()
try {
    $digest = $hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($userSid + '|' + $scriptPath.ToLowerInvariant()))
    $suffix = ([BitConverter]::ToString($digest)).Replace('-', '').Substring(0, 16)
} finally {
    $hasher.Dispose()
}
$taskName = 'NeteaseFreeLikes-' + $suffix

if ($Command -eq 'install') {
    if (-not (Test-Path -LiteralPath $scriptPath -PathType Leaf)) {
        throw "Missing colocated script: $scriptPath"
    }
    $pythonw = Get-PythonWindowless $PythonPath
    $escapedPython = [Security.SecurityElement]::Escape($pythonw)
    $escapedArguments = [Security.SecurityElement]::Escape($arguments)
    $escapedRepo = [Security.SecurityElement]::Escape($repoPath)
    $start = (Get-Date).AddMinutes(30).ToString('yyyy-MM-ddTHH:mm:ss')
    # No Duration or EndBoundary: the 30-minute repetition has no end date.
    $xml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Free-likes sync for the current interactive user.</Description></RegistrationInfo>
  <Triggers><TimeTrigger><Repetition><Interval>PT30M</Interval><StopAtDurationEnd>false</StopAtDurationEnd></Repetition><StartBoundary>$start</StartBoundary><Enabled>true</Enabled></TimeTrigger></Triggers>
  <Principals><Principal id="User"><UserId>$userSid</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <Enabled>true</Enabled><Hidden>false</Hidden>
    <ExecutionTimeLimit>PT15M</ExecutionTimeLimit>
  </Settings>
  <Actions Context="User"><Exec><Command>$escapedPython</Command><Arguments>$escapedArguments</Arguments><WorkingDirectory>$escapedRepo</WorkingDirectory></Exec></Actions>
</Task>
"@
    $definition = [xml]$xml
    if ($definition.Task.Triggers.TimeTrigger.Repetition.Interval -ne 'PT30M' -or
        $definition.Task.Principals.Principal.LogonType -ne 'InteractiveToken' -or
        $definition.Task.Actions.Exec.Arguments -cne $arguments) {
        throw 'Offline definition validation failed.'
    }
    if ($ValidateOnly) { $xml; return }
}

Import-Module ScheduledTasks -ErrorAction Stop
# Enumerate first so a query failure cannot be mistaken for an absent task.
$existing = Get-ScheduledTask -TaskPath '\' | Where-Object { $_.TaskName -eq $taskName }
if ($existing) { Assert-OwnedTask $existing }

switch ($Command) {
    'install' {
        Register-ScheduledTask -TaskPath '\' -TaskName $taskName -Xml $xml -Force | Out-Null
        Write-Output "Installed $taskName (every 30 minutes while this user is logged on)."
    }
    'status' {
        if (-not $existing) { Write-Output "Not installed: $taskName"; return }
        $info = Get-ScheduledTaskInfo -TaskPath '\' -TaskName $taskName
        [pscustomobject]@{
            TaskName = $taskName
            State = $existing.State
            LastRunTime = $info.LastRunTime
            LastTaskResult = $info.LastTaskResult
            NextRunTime = $info.NextRunTime
            Python = $existing.Actions[0].Execute
            Arguments = $existing.Actions[0].Arguments
            WorkingDirectory = $existing.Actions[0].WorkingDirectory
        }
    }
    'remove' {
        if (-not $existing) { Write-Output "Not installed: $taskName"; return }
        Unregister-ScheduledTask -TaskPath '\' -TaskName $taskName -Confirm:$false
        Write-Output "Removed $taskName."
    }
}
