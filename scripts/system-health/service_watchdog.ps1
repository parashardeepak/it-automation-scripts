<#
.SYNOPSIS
    Monitors and auto-restarts critical Windows services.

.DESCRIPTION
    Reads a list of (Computer, Service) pairs and ensures each service is
    running. If a service is stopped, attempts a restart and logs the event.
    Designed to run as a scheduled task every 5–15 minutes.

.PARAMETER ConfigPath
    Path to a CSV with columns: ComputerName, ServiceName, Critical (Yes/No).

.PARAMETER MaxRestartAttempts
    How many restart attempts before alerting. Default 2.

.EXAMPLE
    .\service_watchdog.ps1 -ConfigPath .\services.csv

.NOTES
    Requires: Remoting enabled (WinRM) for remote checks.
#>

[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [Parameter(Mandatory)]
    [ValidateScript({ Test-Path $_ })]
    [string]$ConfigPath,

    [int]$MaxRestartAttempts = 2,

    [string]$LogPath = './logs'
)

if (-not (Test-Path $LogPath)) { New-Item -ItemType Directory -Path $LogPath | Out-Null }
$timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$logFile   = Join-Path $LogPath "service-watchdog-$timestamp.log"

function Write-Log {
    param([string]$Message, [string]$Level = 'INFO')
    "$([DateTime]::Now.ToString('yyyy-MM-dd HH:mm:ss')) [$Level] $Message" |
        Add-Content -Path $logFile
    Write-Verbose $Message
}

$entries = Import-Csv -Path $ConfigPath
$results = foreach ($e in $entries) {

    $computer = $e.ComputerName
    $svcName  = $e.ServiceName

    try {
        $svc = Get-Service -ComputerName $computer -Name $svcName -ErrorAction Stop
    } catch {
        Write-Log "Cannot reach $svcName on $computer : $_" 'ERROR'
        [PSCustomObject]@{ Computer=$computer; Service=$svcName; Action='unreachable'; Final='ERROR' }
        continue
    }

    if ($svc.Status -eq 'Running') {
        Write-Log "$svcName on $computer : Running"
        [PSCustomObject]@{ Computer=$computer; Service=$svcName; Action='none'; Final='Running' }
        continue
    }

    Write-Log "$svcName on $computer is $($svc.Status). Attempting restart." 'WARN'

    if ($PSCmdlet.ShouldProcess("$svcName on $computer", "Start service")) {
        $attempt = 0
        $started = $false
        while ($attempt -lt $MaxRestartAttempts -and -not $started) {
            $attempt++
            try {
                Start-Service -InputObject $svc -ErrorAction Stop
                Start-Sleep -Seconds 3
                $svc.Refresh()
                if ($svc.Status -eq 'Running') {
                    $started = $true
                    Write-Log "Started $svcName on $computer (attempt $attempt)"
                }
            } catch {
                Write-Log "Attempt $attempt failed: $_" 'ERROR'
                Start-Sleep -Seconds 5
            }
        }

        $finalStatus = if ($started) { 'Recovered' } else { 'FAILED' }
        if (-not $started) { Write-Log "Could not restart $svcName on $computer (Critical=$($e.Critical))" 'ERROR' }

        [PSCustomObject]@{
            Computer = $computer
            Service  = $svcName
            Action   = "restart x$attempt"
            Final    = $finalStatus
        }
    }
}

$reportPath = Join-Path $LogPath "service-watchdog-$timestamp.csv"
$results | Export-Csv -Path $reportPath -NoTypeInformation
Write-Host "Watchdog complete. Report: $reportPath" -ForegroundColor Green
