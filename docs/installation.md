# Installation Guide

This document covers prerequisites, installation, and first-run validation.

## Prerequisites

| Component | Version | Notes |
|-----------|---------|-------|
| PowerShell | 5.1 or 7.x | Windows 10/Server 2016+ ships with 5.1 |
| Python | 3.9+ | Use `python --version` to check |
| Bash | 5.x | Linux/macOS only |
| Git | 2.30+ | For cloning and config-version control |
| nmap | 7.x | Required by `network_inventory.py` |
| LibreOffice | optional | For docx-to-PDF in reporting workflows |

## Clone and Install

```bash
git clone https://github.com/USERNAME/it-automation-scripts.git
cd it-automation-scripts

# Python virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate         # Linux/macOS
.\.venv\Scripts\Activate.ps1      # Windows PowerShell

# Install Python dependencies
pip install -r requirements.txt
```

## PowerShell Modules

Some PowerShell scripts depend on optional modules. Install them as a one-time setup:

```powershell
# Active Directory cmdlets (RSAT)
Install-WindowsFeature RSAT-AD-PowerShell        # Server
Add-WindowsCapability -Online -Name "Rsat.ActiveDirectory.DS-LDS.Tools~~~~0.0.1.0"  # Windows 10/11

# Patch reporting
Install-Module -Name PSWindowsUpdate -Scope CurrentUser -Force

# Optional: for advanced reporting
Install-Module -Name ImportExcel -Scope CurrentUser -Force
```

## Configuration

Copy the example configuration and customise it for your environment:

```bash
cp examples/config.example.yaml config.yaml
cp examples/services.example.csv services.csv
cp examples/log_paths.example.json log_paths.json
```

`config.yaml` is git-ignored. Never commit real secrets.

## Environment Variables

Several scripts read sensitive values from environment variables rather than the config file:

| Variable | Used by | Purpose |
|----------|---------|---------|
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | `send_email_report.py` | SMTP credentials |
| `TEAMS_WEBHOOK` | `Send-TeamsNotification.ps1` | Teams incoming webhook |
| `SLACK_WEBHOOK` | `slack_notifier.py` | Slack incoming webhook |
| `SWITCH_PASSWORD`, `SWITCH_ENABLE` | `cisco_config_backup.py`, `audit_log_collector.py` | Network device credentials |

On Linux/macOS, place these in `~/.profile` or a sourced `.env` file.
On Windows, set them via System Properties → Environment Variables, or for a session:

```powershell
$env:TEAMS_WEBHOOK = 'https://outlook.office.com/webhook/...'
```

## First-Run Validation

Each script supports a dry-run mode. Use it before any production execution:

```bash
# Python
python scripts/system-health/disk_health_check.py --config config.yaml --dry-run
python scripts/network-inventory/network_inventory.py --config config.yaml --dry-run

# PowerShell
.\scripts\ad-management\New-ADUserOnboarding.ps1 -CsvPath .\new_hires.csv -WhatIf

# Bash
./scripts/security-compliance/hardening_checker.sh
```

If a script reports configuration errors, fix them before continuing.

## Scheduling

### Windows Task Scheduler

```powershell
$action  = New-ScheduledTaskAction -Execute 'pwsh.exe' `
    -Argument '-File C:\Scripts\it-automation-scripts\scripts\system-health\service_watchdog.ps1 -ConfigPath C:\Scripts\it-automation-scripts\services.csv'
$trigger = New-ScheduledTaskTrigger -Daily -At 6am
Register-ScheduledTask -TaskName 'IT-Service-Watchdog' -Action $action -Trigger $trigger -RunLevel Highest
```

### Linux cron

```cron
# /etc/cron.d/it-automation
0 2 * * * itadmin /usr/bin/python3 /opt/it-automation-scripts/scripts/database-housekeeping/db_backup_runner.py --config /opt/it-automation-scripts/config.yaml >> /var/log/it-automation/backup.log 2>&1
0 6 * * * itadmin /usr/bin/python3 /opt/it-automation-scripts/scripts/system-health/disk_health_check.py --config /opt/it-automation-scripts/config.yaml >> /var/log/it-automation/disk.log 2>&1
```

## Troubleshooting

| Symptom | Likely cause |
|---------|--------------|
| `ImportError: paramiko` | Forgot to `pip install -r requirements.txt` |
| `Get-ADUser : The term ... is not recognized` | RSAT not installed on the host |
| `nmap: not found` | Install via package manager (`apt install nmap`, `winget install nmap`) |
| `Authentication failed` (SMTP) | Verify env vars and that the SMTP relay accepts the source IP |
| `Connection refused` (Netmiko) | Check SSH ACLs on the device and that the user has appropriate privilege level |
