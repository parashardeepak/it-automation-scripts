<#
.SYNOPSIS
    Exports a complete Active Directory group membership report.

.DESCRIPTION
    Walks every security and distribution group in the domain (or a specified
    OU) and exports a CSV mapping each group to its members. Useful for
    quarterly access reviews and SOX/ISO 27001 audit evidence.

.PARAMETER SearchBase
    Optional OU to limit the search. Defaults to the whole domain.

.PARAMETER OutputPath
    Where to write the CSV report.

.PARAMETER IncludeNested
    Recursively expand nested group memberships.

.EXAMPLE
    .\Get-ADGroupMembershipReport.ps1 -IncludeNested

.NOTES
    Requires: ActiveDirectory module.
#>

[CmdletBinding()]
param(
    [string]$SearchBase,
    [string]$OutputPath = './reports',
    [switch]$IncludeNested
)

Import-Module ActiveDirectory -ErrorAction Stop

if (-not (Test-Path $OutputPath)) { New-Item -ItemType Directory -Path $OutputPath | Out-Null }
$timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'

$groupParams = @{ Filter = '*'; Properties = 'Description', 'GroupCategory', 'GroupScope', 'whenCreated' }
if ($SearchBase) { $groupParams.SearchBase = $SearchBase }

$groups = Get-ADGroup @groupParams
Write-Host "Processing $($groups.Count) group(s)..." -ForegroundColor Cyan

$rows = foreach ($g in $groups) {
    try {
        $members = if ($IncludeNested) {
            Get-ADGroupMember -Identity $g -Recursive -ErrorAction Stop
        } else {
            Get-ADGroupMember -Identity $g -ErrorAction Stop
        }

        if (-not $members) {
            [PSCustomObject]@{
                GroupName     = $g.Name
                GroupCategory = $g.GroupCategory
                GroupScope    = $g.GroupScope
                Description   = $g.Description
                MemberName    = '<empty>'
                MemberType    = ''
                MemberSAM     = ''
            }
        } else {
            foreach ($m in $members) {
                [PSCustomObject]@{
                    GroupName     = $g.Name
                    GroupCategory = $g.GroupCategory
                    GroupScope    = $g.GroupScope
                    Description   = $g.Description
                    MemberName    = $m.Name
                    MemberType    = $m.objectClass
                    MemberSAM     = $m.SamAccountName
                }
            }
        }
    } catch {
        Write-Warning "Could not enumerate group $($g.Name): $_"
    }
}

$csvPath = Join-Path $OutputPath "ad-group-membership-$timestamp.csv"
$rows | Export-Csv -Path $csvPath -NoTypeInformation

Write-Host "`nExported $($rows.Count) row(s) covering $($groups.Count) group(s)" -ForegroundColor Green
Write-Host "Report: $csvPath" -ForegroundColor Green
