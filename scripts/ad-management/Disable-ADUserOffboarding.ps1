<#
.SYNOPSIS
    Offboards an Active Directory user securely and reversibly.

.DESCRIPTION
    Disables the account, resets the password to a random value, removes
    group memberships (with backup), moves the account to a "Disabled
    Users" OU, hides from GAL, and exports a record of changes.

.PARAMETER Identity
    SamAccountName of the user to offboard.

.PARAMETER DisabledOU
    Distinguished name of the OU to move the user to.

.PARAMETER ArchivePath
    Folder to store group membership backup CSV.

.EXAMPLE
    .\Disable-ADUserOffboarding.ps1 -Identity john.doe `
        -DisabledOU "OU=Disabled,DC=example,DC=local" -WhatIf

.NOTES
    Requires: ActiveDirectory module.
    Author : IT Automation Scripts
#>

[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'High')]
param(
    [Parameter(Mandatory)]
    [string]$Identity,

    [Parameter(Mandatory)]
    [string]$DisabledOU,

    [string]$ArchivePath = './logs/offboarding',

    [string]$LogPath = './logs'
)

Import-Module ActiveDirectory -ErrorAction Stop

if (-not (Test-Path $LogPath))     { New-Item -ItemType Directory -Path $LogPath     | Out-Null }
if (-not (Test-Path $ArchivePath)) { New-Item -ItemType Directory -Path $ArchivePath | Out-Null }

$timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$logFile   = Join-Path $LogPath "offboarding-$timestamp.log"

function Write-Log {
    param([string]$Message, [string]$Level = 'INFO')
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') [$Level] $Message"
    Add-Content -Path $logFile -Value $line
    Write-Verbose $Message
}

function New-RandomPassword {
    -join ((33..126) | Get-Random -Count 24 | ForEach-Object { [char]$_ })
}

try {
    $user = Get-ADUser -Identity $Identity -Properties MemberOf, EmailAddress, Department -ErrorAction Stop
} catch {
    Write-Log "User '$Identity' not found." 'ERROR'
    throw "User not found: $Identity"
}

Write-Log "=== Offboarding $Identity ($($user.DistinguishedName)) ==="

# 1. Backup group memberships
$groupBackup = Join-Path $ArchivePath "$Identity-groups-$timestamp.csv"
$user.MemberOf |
    ForEach-Object { Get-ADGroup $_ | Select-Object Name, DistinguishedName } |
    Export-Csv -Path $groupBackup -NoTypeInformation
Write-Log "Backed up $($user.MemberOf.Count) group membership(s) to $groupBackup"

if ($PSCmdlet.ShouldProcess($Identity, "Disable, reset password, remove groups, move to $DisabledOU")) {

    # 2. Disable account
    Disable-ADAccount -Identity $Identity -ErrorAction Stop
    Write-Log "Account disabled."

    # 3. Reset password
    $newPwd = ConvertTo-SecureString (New-RandomPassword) -AsPlainText -Force
    Set-ADAccountPassword -Identity $Identity -NewPassword $newPwd -Reset
    Write-Log "Password reset to random value."

    # 4. Remove from groups (except Domain Users)
    foreach ($groupDn in $user.MemberOf) {
        try {
            Remove-ADGroupMember -Identity $groupDn -Members $Identity -Confirm:$false -ErrorAction Stop
            Write-Log "Removed from $groupDn"
        } catch {
            Write-Log "Could not remove from $groupDn : $_" 'WARN'
        }
    }

    # 5. Hide from GAL (Exchange attribute)
    Set-ADUser -Identity $Identity -Replace @{msExchHideFromAddressLists = $true} -ErrorAction SilentlyContinue
    Write-Log "Hidden from GAL (if Exchange attributes present)."

    # 6. Add description with offboarding date
    $note = "Offboarded $(Get-Date -Format 'yyyy-MM-dd') by $($env:USERNAME)"
    Set-ADUser -Identity $Identity -Description $note
    Write-Log "Description set to: $note"

    # 7. Move to Disabled OU
    Move-ADObject -Identity $user.DistinguishedName -TargetPath $DisabledOU
    Write-Log "Moved to $DisabledOU"

    Write-Host "Offboarding complete for $Identity. Group backup: $groupBackup" -ForegroundColor Green
}

Write-Log "=== Offboarding $Identity finished ==="
