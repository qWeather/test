# Register a Windows Scheduled Task that runs `run_generate_if_last_day.ps1` daily at 23:55.
# Run this PowerShell script as Administrator to register the task.

$taskName = "GenerateMonthlyBudgetIfLastDay"
$scriptPath = "F:\Coding\test\scripts\run_generate_if_last_day.ps1"
$action = New-ScheduledTaskAction -Execute 'Powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File \"$scriptPath\""
$trigger = New-ScheduledTaskTrigger -Daily -At 23:55
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Force
Write-Output "Scheduled task '$taskName' registered to run daily at 23:55 and will execute generate_budget.py only on the last day of the month."

