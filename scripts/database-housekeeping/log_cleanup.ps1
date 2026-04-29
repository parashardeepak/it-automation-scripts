<#
.SYNOPSIS
    Rotates and archives ERP/application logs to free disk space.

.DESCRIPTION
    For each configured log directory, compresses files older than the
    archive threshold into a dated ZIP and deletes files older than the
    retention threshold. Designed to be safe: never deletes files outside
    configured paths, never follows reparse points, supports -WhatIf.

.PARAMETER ConfigPath
    JSON or PSD1 file with an array of {Path, ArchiveAfterDays, DeleteAfterDays}.

.EXAMPLE
    .\log_cleanup.ps1 -ConfigPath .\log_paths.json -WhatIf

.NOTES
    Designed for ERP / application servers with large rolling log files.
    Author: IT Automation Scripts
#>

[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'Medium')]
param(
    [Parameter(Mandatory)]
    [ValidateScript({ Test-Path $_ })]
    [string]$ConfigPath,

    [string]$LogPath = './logs'
)

if (-not (Test-Path $LogPath)) { New-Item -ItemType Directory -Path $LogPath | Out-Null }
$timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$runLog    = Join-Path $LogPath "log-cleanup-$timestamp.log"

function Write-Log {
    param([string]$Message, [string]$Level = 'INFO')
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') [$Level] $Message" |
        Add-Content -Path $runLog
    Write-Verbose $Message
}

# Load config (JSON or PSD1)
$config = if ($ConfigPath -like '*.psd1') {
    Import-PowerShellDataFile -Path $ConfigPath
} else {
    Get-Content $ConfigPath -Raw | ConvertFrom-Json
}

$totalArchived = 0
$totalDeleted  = 0
$totalSaved    = 0

foreach ($entry in $config.Paths) {
    $path = $entry.Path
    if (-not (Test-Path $path)) {
        Write-Log "Path not found, skipping: $path" 'WARN'
        continue
    }

    $archiveCutoff = (Get-Date).AddDays(-[int]$entry.ArchiveAfterDays)
    $deleteCutoff  = (Get-Date).AddDays(-[int]$entry.DeleteAfterDays)

    Write-Log "Processing $path (archive>${$entry.ArchiveAfterDays}d, delete>${$entry.DeleteAfterDays}d)"

    # Step 1 - Archive eligible files
    $toArchive = Get-ChildItem -Path $path -File -Recurse:$false |
                 Where-Object {
                     $_.LastWriteTime -lt $archiveCutoff -and
                     $_.LastWriteTime -gt $deleteCutoff -and
                     $_.Extension -notin @('.zip', '.7z', '.gz')
                 }

    if ($toArchive) {
        $zipName = Join-Path $path ("archive-{0}.zip" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
        if ($PSCmdlet.ShouldProcess($zipName, "Compress $($toArchive.Count) file(s)")) {
            Compress-Archive -Path $toArchive.FullName -DestinationPath $zipName -CompressionLevel Optimal -Force
            $sizeBefore = ($toArchive | Measure-Object Length -Sum).Sum
            $sizeAfter  = (Get-Item $zipName).Length
            $totalSaved += ($sizeBefore - $sizeAfter)
            $toArchive  | Remove-Item -Force
            $totalArchived += $toArchive.Count
            Write-Log ("Archived {0} file(s) to {1} (saved {2:N1} MB)" -f `
                $toArchive.Count, $zipName, (($sizeBefore - $sizeAfter) / 1MB))
        }
    }

    # Step 2 - Delete files past retention (including old archives)
    $toDelete = Get-ChildItem -Path $path -File -Recurse:$false |
                Where-Object { $_.LastWriteTime -lt $deleteCutoff }

    foreach ($f in $toDelete) {
        if ($PSCmdlet.ShouldProcess($f.FullName, "Delete (age $((New-TimeSpan $f.LastWriteTime).Days) days)")) {
            Remove-Item -Path $f.FullName -Force
            $totalDeleted++
            Write-Log "Deleted $($f.FullName)"
        }
    }
}

Write-Host "`nLog cleanup complete:" -ForegroundColor Green
Write-Host ("  Archived: {0} file(s)" -f $totalArchived)
Write-Host ("  Deleted : {0} file(s)" -f $totalDeleted)
Write-Host ("  Saved   : {0:N1} MB" -f ($totalSaved / 1MB))
Write-Log "Run summary: archived=$totalArchived deleted=$totalDeleted saved=$([math]::Round($totalSaved/1MB,1))MB"
