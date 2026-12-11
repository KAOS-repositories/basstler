# Ends every running instance of a scheduled task together with every process it
# started, and waits until the Task Scheduler no longer counts any as running:
# `schtasks /End` ends only the action's own process, and the server that process
# started would go on holding its port; a task run while an instance still counts as
# running is refused.
param(
    [Parameter(Mandatory = $true)][string] $TaskName,
    [int] $TimeoutSeconds = 30
)

$ErrorActionPreference = 'Stop'
$scheduler = New-Object -ComObject Schedule.Service
$scheduler.Connect()
$task = $scheduler.GetFolder('\').GetTasks(0) | Where-Object { $_.Name -eq $TaskName }
if ($null -eq $task) {
    exit 0
}
foreach ($instance in $task.GetInstances(0)) {
    taskkill.exe /F /T /PID $instance.EnginePID
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
while ($task.GetInstances(0).Count -gt 0) {
    if ((Get-Date) -gt $deadline) {
        Write-Error "the task '$TaskName' still runs $TimeoutSeconds seconds after its processes were ended"
        exit 1
    }
    Start-Sleep -Milliseconds 200
}
