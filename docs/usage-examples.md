# Usage Examples

End-to-end workflows showing how to combine scripts into useful operational pipelines.

## Daily Health-Check Pipeline (Linux)

```bash
#!/usr/bin/env bash
# Daily morning health check, scheduled at 06:00 via cron
set -euo pipefail
cd /opt/it-automation-scripts
source .venv/bin/activate

# 1. Disk health across servers
python scripts/system-health/disk_health_check.py --config config.yaml

# 2. Backup verification
python scripts/system-health/backup_verification.py --config config.yaml

# 3. Email summary to ops team
python scripts/reporting/send_email_report.py \
    --to ops@example.com \
    --subject "Morning Health Check $(date +%F)" \
    --template examples/email_template.html \
    --attach 'reports/disk-health-*.csv' 'reports/backup-verification-*.csv'
```

## Onboarding from HR CSV (Windows)

```powershell
# Run as a domain administrator
Set-Location C:\Scripts\it-automation-scripts

# Dry run to validate the CSV before any changes
.\scripts\ad-management\New-ADUserOnboarding.ps1 -CsvPath C:\HR\new_hires.csv -WhatIf

# Real run — prompts for confirmation
.\scripts\ad-management\New-ADUserOnboarding.ps1 -CsvPath C:\HR\new_hires.csv -Verbose
```

## Quarterly Access Review

```powershell
# Step 1 — Stale accounts
.\scripts\ad-management\Get-ADInactiveUsers.ps1 -Days 90 -IncludeComputers

# Step 2 — Group membership snapshot
.\scripts\ad-management\Get-ADGroupMembershipReport.ps1 -IncludeNested

# Step 3 — Email both reports for review
python scripts\reporting\send_email_report.py `
    --to security@example.com `
    --subject "Quarterly Access Review" `
    --body "Attached: stale accounts and group membership for Q1 review." `
    --attach 'reports\ad-inactive-*.csv' 'reports\ad-group-membership-*.csv'
```

## Network Discovery & Change Detection

Run weekly. Diff the latest inventory against the previous to detect new devices.

```bash
# Sunday 02:00 cron
python scripts/network-inventory/network_inventory.py --config config.yaml

# Compare to the previous week's CSV
prev=$(ls -t reports/network-inventory-*.csv | sed -n '2p')
curr=$(ls -t reports/network-inventory-*.csv | sed -n '1p')
diff <(sort "$prev") <(sort "$curr") > reports/network-changes.txt || true

# Alert if anything changed
if [[ -s reports/network-changes.txt ]]; then
    python scripts/reporting/slack_notifier.py \
        --title "Network inventory changed" \
        --severity warning \
        --message "$(head -50 reports/network-changes.txt)"
fi
```

## Network Device Config Backup with Git

```bash
# One-time setup
cd /opt/config-archive
git init
git config user.name  "IT Automation"
git config user.email "it-automation@example.com"

# Nightly cron job
python /opt/it-automation-scripts/scripts/network-inventory/cisco_config_backup.py \
    --config /opt/it-automation-scripts/config.yaml \
    --git-commit
```

Now `git log` and `git diff` show exactly what changed on each device, by date.

## Database Backup with Notification

```bash
python scripts/database-housekeeping/db_backup_runner.py --config config.yaml \
    && python scripts/reporting/slack_notifier.py \
        --title "DB backups complete" --severity good \
        --message "All scheduled database backups completed successfully." \
    || python scripts/reporting/slack_notifier.py \
        --title "DB backup FAILURE" --severity critical \
        --message "One or more backups failed. Check reports/db-backup-report-*.csv."
```

## Patch Compliance Reporting (Windows)

```powershell
# Generate the report
.\scripts\security-compliance\Get-PatchComplianceReport.ps1 -DaysOverdue 30

# Send a Teams card with the count of non-compliant systems
$report = Import-Csv (Get-ChildItem .\reports\patch-compliance-*.csv | Sort-Object LastWriteTime -Desc | Select-Object -First 1)
$noncompliant = ($report | Where-Object Status -eq 'Non-Compliant').Count
.\scripts\reporting\Send-TeamsNotification.ps1 `
    -Title "Patch Compliance Report" `
    -Severity $(if ($noncompliant -gt 5) { 'Critical' } elseif ($noncompliant -gt 0) { 'Warning' } else { 'Info' }) `
    -Source "Patch Compliance" `
    -Details "Non-compliant systems: $noncompliant of $($report.Count) total. See attached report."
```

## Linux Hardening Audit Across a Fleet

```bash
# Run hardening_checker.sh on every Linux server in the inventory
while read -r host; do
    ssh "$host" 'bash -s' --json < scripts/security-compliance/hardening_checker.sh \
        > "reports/hardening-${host}.json"
done < linux_hosts.txt

# Aggregate failures
jq -r '.results[] | select(.status=="FAIL") | "\(.id)\t\(.desc)"' reports/hardening-*.json \
    | sort | uniq -c | sort -rn
```
