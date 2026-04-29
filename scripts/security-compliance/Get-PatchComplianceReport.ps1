<#
.SYNOPSIS
    Generates a Windows patch compliance report across the fleet.

.DESCRIPTION
    Queries each computer in scope (from AD or a list) for installed and
    pending updates. Classifies each system by patch status and exports a
    CSV plus a summary suitable for management dashboards.

.PARAMETER ComputerList
    Path to a text file with one hostname per line. If omitted, queries
    all enabled computer accounts in AD.

.PARAMETER DaysOverdue
    Threshold (days) after which a missing patch is considered overdue.

.PARAMETER OutputPath
    Where to write the CSV report.

.EXAMPLE
    .\Get-PatchComplianceReport.ps1 -DaysOverdue 30

.NOTES
    Requires: PSWindowsUpdate module on targets, WinRM enabled,
              admin credentials in current session.
#>

[CmdletBinding()]
param(
    [string]$ComputerList,
    [int]$DaysOverdue = 30,
    [string]$OutputPath = './reports'
)

if (-not (Test-Path $OutputPath)) { New-Item -ItemType Directory -Path $OutputPath | Out-Null }
$timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'

# Determine scope
if ($ComputerList -and (Test-Path $ComputerList)) {
    $computers = Get-Content $ComputerList | Where-Object { $_ -and $_ -notmatch '^#' }
} else {
    Import-Module ActiveDirectory -ErrorAction Stop
    $computers = (Get-ADComputer -Filter { Enabled -eq $true } -Properties OperatingSystem |
                  Where-Object { $_.OperatingSystem -like '*Windows*' }).Name
}

Write-Host "Auditing $($computers.Count) computer(s)..." -ForegroundColor Cyan

$cutoff = (Get-Date).AddDays(-$DaysOverdue)

$report = foreach ($c in $computers) {
    Write-Verbose "Checking $c"
    try {
        $session = New-PSSession -ComputerName $c -ErrorAction Stop

        $data = Invoke-Command -Session $session -ScriptBlock {
            $hotfix = Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 1
            $os     = Get-CimInstance Win32_OperatingSystem
            $boot   = $os.LastBootUpTime

            # Pending update count via Microsoft Update API
            $pending = 0
            try {
                $session  = New-Object -ComObject Microsoft.Update.Session
                $searcher = $session.CreateUpdateSearcher()
                $result   = $searcher.Search("IsInstalled=0 and IsHidden=0")
                $pending  = $result.Updates.Count
            } catch { $pending = -1 }

            [PSCustomObject]@{
                LastInstalledKB = $hotfix.HotFixID
                LastInstalledOn = $hotfix.InstalledOn
                PendingUpdates  = $pending
                OSVersion       = $os.Caption
                LastBoot        = $boot
            }
        }

        Remove-PSSession $session

        $status = if ($data.PendingUpdates -gt 0 -or
                      $data.LastInstalledOn -lt $cutoff) { 'Non-Compliant' } else { 'Compliant' }

        [PSCustomObject]@{
            Computer        = $c
            Status          = $status
            OS              = $data.OSVersion
            LastInstalledKB = $data.LastInstalledKB
            LastInstalledOn = $data.LastInstalledOn
            PendingUpdates  = $data.PendingUpdates
            LastBoot        = $data.LastBoot
        }
    } catch {
        [PSCustomObject]@{
            Computer        = $c
            Status          = 'Unreachable'
            OS              = ''
            LastInstalledKB = ''
            LastInstalledOn = ''
            PendingUpdates  = -1
            LastBoot        = ''
        }
    }
}

$csv = Join-Path $OutputPath "patch-compliance-$timestamp.csv"
$report | Export-Csv -Path $csv -NoTypeInformation

Write-Host "`nReport saved: $csv" -ForegroundColor Green
$report | Group-Object Status | ForEach-Object {
    Write-Host ("  {0,-15} : {1}" -f $_.Name, $_.Count)
}
