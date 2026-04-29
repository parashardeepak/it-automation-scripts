<#
.SYNOPSIS
    Identifies Active Directory accounts inactive beyond a threshold.

.DESCRIPTION
    Reports user and computer accounts that haven't logged on in more than
    N days. Useful for security audits, license reclamation, and identifying
    stale accounts that should be disabled or removed.

.PARAMETER Days
    Inactivity threshold. Defaults to 90 days.

.PARAMETER IncludeComputers
    Include stale computer accounts in the report.

.PARAMETER OutputPath
    Where to write the CSV report. Defaults to ./reports/.

.EXAMPLE
    .\Get-ADInactiveUsers.ps1 -Days 60 -IncludeComputers

.NOTES
    Requires: ActiveDirectory module, read access to AD.
#>

[CmdletBinding()]
param(
    [int]$Days = 90,
    [switch]$IncludeComputers,
    [string]$OutputPath = './reports'
)

Import-Module ActiveDirectory -ErrorAction Stop

if (-not (Test-Path $OutputPath)) { New-Item -ItemType Directory -Path $OutputPath | Out-Null }

$timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$cutoff    = (Get-Date).AddDays(-$Days)

Write-Host "Searching for accounts inactive since $cutoff..." -ForegroundColor Cyan

# Inactive users
$inactiveUsers = Search-ADAccount -AccountInactive -TimeSpan ([timespan]::FromDays($Days)) -UsersOnly |
    Where-Object { $_.Enabled -eq $true } |
    ForEach-Object {
        $u = Get-ADUser $_.SamAccountName -Properties LastLogonDate, Department, Title, EmailAddress, whenCreated
        [PSCustomObject]@{
            Type           = 'User'
            SamAccountName = $u.SamAccountName
            DisplayName    = $u.Name
            Email          = $u.EmailAddress
            Department     = $u.Department
            Title          = $u.Title
            LastLogon      = $u.LastLogonDate
            Created        = $u.whenCreated
            DaysInactive   = if ($u.LastLogonDate) { (New-TimeSpan $u.LastLogonDate).Days } else { 'Never' }
            DistinguishedName = $u.DistinguishedName
        }
    }

Write-Host "Found $($inactiveUsers.Count) inactive user account(s)." -ForegroundColor Yellow

$results = @($inactiveUsers)

if ($IncludeComputers) {
    $inactiveComputers = Search-ADAccount -AccountInactive -TimeSpan ([timespan]::FromDays($Days)) -ComputersOnly |
        Where-Object { $_.Enabled -eq $true } |
        ForEach-Object {
            $c = Get-ADComputer $_.SamAccountName -Properties LastLogonDate, OperatingSystem, whenCreated
            [PSCustomObject]@{
                Type              = 'Computer'
                SamAccountName    = $c.SamAccountName
                DisplayName       = $c.Name
                Email             = ''
                Department        = ''
                Title             = $c.OperatingSystem
                LastLogon         = $c.LastLogonDate
                Created           = $c.whenCreated
                DaysInactive      = if ($c.LastLogonDate) { (New-TimeSpan $c.LastLogonDate).Days } else { 'Never' }
                DistinguishedName = $c.DistinguishedName
            }
        }
    Write-Host "Found $($inactiveComputers.Count) inactive computer account(s)." -ForegroundColor Yellow
    $results += $inactiveComputers
}

$csvPath = Join-Path $OutputPath "ad-inactive-$timestamp.csv"
$results | Sort-Object DaysInactive -Descending |
           Export-Csv -Path $csvPath -NoTypeInformation

Write-Host "`nReport saved: $csvPath" -ForegroundColor Green
Write-Host "Total stale accounts: $($results.Count)" -ForegroundColor Green

# Summary table
$results | Group-Object Type | ForEach-Object {
    Write-Host ("  {0,-12} : {1}" -f $_.Name, $_.Count)
}
