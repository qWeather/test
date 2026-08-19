# Run this PowerShell script daily at a fixed time (e.g. 23:55).
# It will execute generate_budget.py only if today is the last day of the month.

$today = Get-Date
$tomorrow = $today.AddDays(1)
if ($tomorrow.Day -eq 1) {
    # It's the last day of the month
    $python = "python"
    $script = "F:\Coding\test\generate_budget.py"
    Write-Output "Last day of month — running generate_budget.py"
    & $python $script
} else {
    Write-Output "Not last day of month — skipping"
}

