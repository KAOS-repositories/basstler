# Installs the plan site's service on this Windows computer as a user does, then checks
# what the installation leaves behind: the Task Scheduler task, the Start Menu shortcut
# and the site answering on its port.
#
# Run from any directory, by an interpreter that has basstler installed.
param(
    # The port on 127.0.0.1 the site is served from.
    [int] $Port = 8765,
    # How long to wait for the task to answer on the port.
    [int] $WaitSeconds = 60,
    # Check the task and the shortcut only, where no user is logged on to run the task.
    [switch] $WithoutLogon
)

$ErrorActionPreference = 'Stop'
$taskName = 'basstler-plan-site'
$shortcut = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Basstler plans.url'

# Outside a checkout, so no registry is read from a notes branch.
Set-Location $env:TEMP

python -m basstler.plan_site.local_commands install-service --port $Port
if ($LASTEXITCODE -ne 0) { throw "install-service failed with status $LASTEXITCODE" }

schtasks /Query /TN $taskName /V /FO LIST
if ($LASTEXITCODE -ne 0) { throw "the Task Scheduler does not know $taskName" }

if (-not (Test-Path -LiteralPath $shortcut)) { throw "no shortcut at $shortcut" }
Get-Content -LiteralPath $shortcut

if ($WithoutLogon) {
    Write-Output "The task is registered and the shortcut written; no logon runs the task here."
    exit 0
}

$deadline = (Get-Date).AddSeconds($WaitSeconds)
while ((Get-Date) -lt $deadline) {
    $client = New-Object System.Net.Sockets.TcpClient
    $connecting = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
    $answered = $connecting.AsyncWaitHandle.WaitOne(1000) -and $client.Connected
    $client.Close()
    if ($answered) {
        Write-Output "The plan site answers on port $Port."
        schtasks /Query /TN $taskName /V /FO CSV /NH
        exit 0
    }
    Start-Sleep -Seconds 1
}
schtasks /Query /TN $taskName /V /FO LIST
throw "the plan site did not answer on port $Port within $WaitSeconds seconds"
