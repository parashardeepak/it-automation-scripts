<#
.SYNOPSIS
    Posts an Adaptive Card incident/alert to a Microsoft Teams channel.

.DESCRIPTION
    Uses an incoming-webhook URL stored in the TEAMS_WEBHOOK environment
    variable (preferred) or passed via -WebhookUrl. Sends a colour-coded
    card with Title, Severity, Source, and Details. Suitable for use at
    the end of monitoring scripts.

.PARAMETER Title
.PARAMETER Severity
    One of Info, Warning, Critical. Controls the card colour.
.PARAMETER Source
    Originating system or script.
.PARAMETER Details
    Body text. Markdown is supported.
.PARAMETER WebhookUrl
    Optional override for the webhook URL.

.EXAMPLE
    .\Send-TeamsNotification.ps1 -Title "Backup Failure" `
        -Severity Critical -Source "db_backup_runner.py" `
        -Details "ERP Production backup failed at 02:14 IST."

.NOTES
    Set the TEAMS_WEBHOOK environment variable for the script to read.
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$Title,

    [ValidateSet('Info','Warning','Critical')]
    [string]$Severity = 'Info',

    [string]$Source = $env:COMPUTERNAME,

    [Parameter(Mandatory)]
    [string]$Details,

    [string]$WebhookUrl = $env:TEAMS_WEBHOOK
)

if (-not $WebhookUrl) {
    throw "No webhook URL provided. Set TEAMS_WEBHOOK env var or pass -WebhookUrl."
}

$colourMap = @{
    'Info'     = 'good'        # green
    'Warning'  = 'warning'     # amber
    'Critical' = 'attention'   # red
}

$card = @{
    type        = 'message'
    attachments = @(
        @{
            contentType = 'application/vnd.microsoft.card.adaptive'
            content     = @{
                '$schema' = 'http://adaptivecards.io/schemas/adaptive-card.json'
                type      = 'AdaptiveCard'
                version   = '1.4'
                body      = @(
                    @{
                        type   = 'TextBlock'
                        size   = 'Large'
                        weight = 'Bolder'
                        text   = $Title
                        color  = $colourMap[$Severity]
                        wrap   = $true
                    },
                    @{
                        type   = 'FactSet'
                        facts  = @(
                            @{ title = 'Severity'; value = $Severity },
                            @{ title = 'Source';   value = $Source },
                            @{ title = 'Time';     value = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss zzz') }
                        )
                    },
                    @{
                        type = 'TextBlock'
                        text = $Details
                        wrap = $true
                    }
                )
            }
        }
    )
}

$body = $card | ConvertTo-Json -Depth 10

try {
    $response = Invoke-RestMethod -Method Post -Uri $WebhookUrl -ContentType 'application/json' -Body $body
    Write-Verbose "Teams response: $response"
    Write-Host "Notification sent." -ForegroundColor Green
} catch {
    Write-Error "Failed to send Teams notification: $_"
    exit 1
}
