# Ends every running instance of a scheduled task together with every process it
# started: `schtasks /End` ends only the action's own process, and the server that
# process started would go on holding its port.
param([Parameter(Mandatory = $true)][string] $TaskName)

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
