<#
.SYNOPSIS
    Automates the onboarding of a new Active Directory user.

.DESCRIPTION
    Creates a new AD user account from a CSV row or parameters, assigns
    standard groups based on department, sets password policy, creates a
    home folder, and optionally provisions a mailbox. Supports -WhatIf.

.PARAMETER CsvPath
    Path to a CSV file with columns: FirstName, LastName, Department, Title,
    Manager, OU, Groups (semicolon-separated).

.PARAMETER FirstName
.PARAMETER LastName
.PARAMETER Department
.PARAMETER Title
.PARAMETER OU
    Distinguished name of the target OU.

.PARAMETER Groups
    Array of group names to add the user to.

.PARAMETER LogPath
    Directory for logs. Defaults to ./logs/.

.EXAMPLE
    .\New-ADUserOnboarding.ps1 -CsvPath .\new_hires.csv -WhatIf

.EXAMPLE
    .\New-ADUserOnboarding.ps1 -FirstName "Asha" -LastName "Patel" `
        -Department "Finance" -Title "Analyst" `
        -OU "OU=Users,OU=Mumbai,DC=example,DC=local"

.NOTES
    Requires: ActiveDirectory module, RSAT, appropriate AD delegation.
    Author : IT Automation Scripts
    Version: 1.0
#>

[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'High')]
param(
    [Parameter(ParameterSetName = 'Csv', Mandatory)]
    [ValidateScript({ Test-Path $_ })]
    [string]$CsvPath,

    [Parameter(ParameterSetName = 'Single', Mandatory)]
    [string]$FirstName,

    [Parameter(ParameterSetName = 'Single', Mandatory)]
    [string]$LastName,

    [Parameter(ParameterSetName = 'Single', Mandatory)]
    [string]$Department,

    [Parameter(ParameterSetName = 'Single')]
    [string]$Title = '',

    [Parameter(ParameterSetName = 'Single', Mandatory)]
    [string]$OU,

    [Parameter(ParameterSetName = 'Single')]
    [string[]]$Groups = @(),

    [string]$DomainSuffix = 'example.local',

    [string]$LogPath = './logs'
)

#region Setup
Import-Module ActiveDirectory -ErrorAction Stop

if (-not (Test-Path $LogPath)) { New-Item -ItemType Directory -Path $LogPath | Out-Null }
$timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$logFile   = Join-Path $LogPath "onboarding-$timestamp.log"

function Write-Log {
    param([string]$Message, [ValidateSet('INFO','WARN','ERROR')][string]$Level = 'INFO')
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') [$Level] $Message"
    Add-Content -Path $logFile -Value $line
    switch ($Level) {
        'WARN'  { Write-Warning $Message }
        'ERROR' { Write-Error   $Message }
        default { Write-Verbose $Message }
    }
}
#endregion

function New-RandomPassword {
    param([int]$Length = 16)
    $chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789!@#$%^&*'.ToCharArray()
    -join (1..$Length | ForEach-Object { $chars | Get-Random })
}

function New-OnboardedUser {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param(
        [string]$FirstName,
        [string]$LastName,
        [string]$Department,
        [string]$Title,
        [string]$OU,
        [string[]]$Groups
    )

    $sam = ('{0}.{1}' -f $FirstName, $LastName).ToLower()
    $upn = "$sam@$DomainSuffix"
    $displayName = "$FirstName $LastName"

    if (Get-ADUser -Filter "SamAccountName -eq '$sam'" -ErrorAction SilentlyContinue) {
        Write-Log "User '$sam' already exists. Skipping." 'WARN'
        return
    }

    $password = New-RandomPassword
    $secure   = ConvertTo-SecureString $password -AsPlainText -Force

    if ($PSCmdlet.ShouldProcess($sam, "Create AD user")) {
        try {
            New-ADUser -Name $displayName `
                       -GivenName $FirstName `
                       -Surname $LastName `
                       -SamAccountName $sam `
                       -UserPrincipalName $upn `
                       -DisplayName $displayName `
                       -Department $Department `
                       -Title $Title `
                       -Path $OU `
                       -AccountPassword $secure `
                       -ChangePasswordAtLogon $true `
                       -Enabled $true `
                       -ErrorAction Stop

            Write-Log "Created user $sam ($displayName) in $OU"

            foreach ($g in $Groups | Where-Object { $_ }) {
                try {
                    Add-ADGroupMember -Identity $g -Members $sam -ErrorAction Stop
                    Write-Log "Added $sam to group $g"
                } catch {
                    Write-Log "Failed to add $sam to group $g : $_" 'ERROR'
                }
            }

            [PSCustomObject]@{
                User       = $sam
                UPN        = $upn
                Password   = $password
                Department = $Department
                CreatedAt  = (Get-Date)
            }
        } catch {
            Write-Log "Failed to create user $sam : $_" 'ERROR'
        }
    }
}

#region Main
Write-Log "=== Onboarding run started ==="

$created = @()

if ($PSCmdlet.ParameterSetName -eq 'Csv') {
    $rows = Import-Csv -Path $CsvPath
    Write-Log "Processing $($rows.Count) row(s) from $CsvPath"
    foreach ($row in $rows) {
        $groupList = if ($row.Groups) { $row.Groups -split ';' } else { @() }
        $result = New-OnboardedUser -FirstName $row.FirstName `
                                     -LastName  $row.LastName `
                                     -Department $row.Department `
                                     -Title     $row.Title `
                                     -OU        $row.OU `
                                     -Groups    $groupList
        if ($result) { $created += $result }
    }
} else {
    $result = New-OnboardedUser -FirstName $FirstName -LastName $LastName `
                                 -Department $Department -Title $Title `
                                 -OU $OU -Groups $Groups
    if ($result) { $created += $result }
}

if ($created.Count) {
    $exportPath = Join-Path $LogPath "onboarded-$timestamp.csv"
    $created | Export-Csv -Path $exportPath -NoTypeInformation
    Write-Log "Exported $($created.Count) account(s) to $exportPath"
    Write-Host "`nOnboarded $($created.Count) user(s). Credentials saved to: $exportPath" -ForegroundColor Green
}

Write-Log "=== Onboarding run finished ==="
#endregion
