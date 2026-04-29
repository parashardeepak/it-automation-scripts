# IT Automation Scripts

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![PowerShell](https://img.shields.io/badge/PowerShell-5.1%2B-5391FE?logo=powershell&logoColor=white)](https://learn.microsoft.com/powershell/)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Bash](https://img.shields.io/badge/Bash-5.x-4EAA25?logo=gnubash&logoColor=white)](https://www.gnu.org/software/bash/)
[![CI](https://github.com/USERNAME/it-automation-scripts/actions/workflows/lint.yml/badge.svg)](https://github.com/USERNAME/it-automation-scripts/actions)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![Maintenance](https://img.shields.io/badge/Maintained-yes-green.svg)](https://github.com/USERNAME/it-automation-scripts/graphs/commit-activity)

> A practical, production-grade collection of automation scripts for network devices, infrastructure, Active Directory, security, and operations — built from two decades of hands-on IT management experience.

This repository is designed for IT teams managing hybrid environments: on-premises infrastructure, network devices, Windows and Linux servers, Active Directory, and the inevitable mix of databases and ERP systems behind them. Every script is documented, parameterized, and written with safety in mind — destructive operations require confirmation, all actions are logged, and credentials are never hardcoded.

---

## Table of Contents

- [Why This Repository](#why-this-repository)
- [Repository Structure](#repository-structure)
- [Quick Start](#quick-start)
- [Script Categories](#script-categories)
- [Requirements](#requirements)
- [Configuration](#configuration)
- [Security Notes](#security-notes)
- [Contributing](#contributing)
- [License](#license)

---

## Why This Repository

Most IT automation lives in private folders, undocumented, on a single admin's laptop. This repo is the opposite: small, focused, well-documented scripts that solve real problems an IT manager faces every week — onboarding users, auditing security posture, sweeping a network, checking backup health, generating reports for leadership.

Each script is intended to be **readable first, runnable second**. Pick one, understand it, adapt it to your environment.

---

## Repository Structure

```
it-automation-scripts/
├── scripts/
│   ├── ad-management/         # Active Directory user lifecycle and audits
│   ├── system-health/         # Disk, service, and backup health checks
│   ├── security-compliance/   # Patch status, audit logs, hardening
│   ├── network-inventory/     # Asset discovery, ping sweeps, port scans
│   ├── database-housekeeping/ # Backups, log cleanup, integrity checks
│   └── reporting/             # Email, Teams, and Slack notifications
├── docs/
│   ├── installation.md
│   ├── configuration.md
│   └── usage-examples.md
├── examples/                  # Sample config files and CSV templates
├── .github/                   # CI workflows and issue templates
├── CONTRIBUTING.md
├── LICENSE
└── README.md
```

---

## Quick Start

```bash
# Clone the repository
git clone https://github.com/USERNAME/it-automation-scripts.git
cd it-automation-scripts

# Python scripts: install dependencies
pip install -r requirements.txt

# PowerShell scripts: ensure required modules
Install-Module -Name ActiveDirectory -Scope CurrentUser
Install-Module -Name PSWindowsUpdate -Scope CurrentUser

# Copy and configure your environment
cp examples/config.example.yaml config.yaml
# Edit config.yaml with your network ranges, AD details, SMTP server, etc.
```

Every script supports `-Help` (PowerShell) or `--help` (Python/Bash) to show usage.

---

## Script Categories

### 🧑‍💼 Active Directory Management
| Script | Purpose | Language |
|--------|---------|----------|
| `New-ADUserOnboarding.ps1` | Create user, assign groups, mailbox, send welcome | PowerShell |
| `Disable-ADUserOffboarding.ps1` | Disable account, archive mail, revoke access | PowerShell |
| `Get-ADInactiveUsers.ps1` | Audit accounts inactive beyond threshold | PowerShell |
| `Get-ADGroupMembershipReport.ps1` | Export full group membership for review | PowerShell |

### 🩺 System Health & Monitoring
| Script | Purpose | Language |
|--------|---------|----------|
| `disk_health_check.py` | Multi-server disk space and SMART status | Python |
| `service_watchdog.ps1` | Monitor and auto-restart critical services | PowerShell |
| `backup_verification.py` | Verify backup completion and file integrity | Python |

### 🔒 Security & Compliance
| Script | Purpose | Language |
|--------|---------|----------|
| `Get-PatchComplianceReport.ps1` | Patch status across Windows fleet | PowerShell |
| `audit_log_collector.py` | Centralize logs from network devices and servers | Python |
| `hardening_checker.sh` | CIS-aligned baseline checks for Linux | Bash |

### 🌐 Network & Inventory
| Script | Purpose | Language |
|--------|---------|----------|
| `network_inventory.py` | Discover live hosts, OS, open ports across subnets | Python |
| `ping_sweep.py` | Fast asynchronous ping sweep with CSV export | Python |
| `cisco_config_backup.py` | Pull and version configs from network devices | Python |

### 🗄️ Database & ERP Housekeeping
| Script | Purpose | Language |
|--------|---------|----------|
| `db_backup_runner.py` | Scheduled backups for MSSQL/MySQL/PostgreSQL | Python |
| `log_cleanup.ps1` | Rotate and archive ERP/application logs | PowerShell |
| `db_integrity_check.py` | Run integrity checks and report failures | Python |

### 📨 Reporting & Notifications
| Script | Purpose | Language |
|--------|---------|----------|
| `send_email_report.py` | HTML email reports with attachments | Python |
| `Send-TeamsNotification.ps1` | Post incident/alert cards to Teams channels | PowerShell |
| `slack_notifier.py` | Send formatted alerts to Slack via webhook | Python |

---

## Requirements

| Component | Version |
|-----------|---------|
| PowerShell | 5.1 or 7.x |
| Python | 3.9+ |
| Bash | 5.x (Linux/macOS) |
| Git | 2.30+ |

Python dependencies are listed in `requirements.txt`. PowerShell scripts list their required modules in the script header.

---

## Configuration

All scripts read from a central `config.yaml` (Python/Bash) or `config.psd1` (PowerShell). Templates are in the `examples/` folder.

**Never commit your real config.** A `.gitignore` rule excludes `config.yaml`, `config.psd1`, and any `*.secret` files.

---

## Security Notes

- 🔐 **No hardcoded credentials.** All scripts read from environment variables, Windows Credential Manager, or a vault.
- 📝 **Everything is logged.** Each script writes timestamped logs to `./logs/`.
- ⚠️ **Destructive actions confirm first.** User deletion, log cleanup, and similar operations require `-Confirm` or `--yes`.
- 🧪 **Test before production.** Every script supports a `-WhatIf` (PowerShell) or `--dry-run` (Python/Bash) mode.

---

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow, coding standards, and pull request checklist.

---

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE) for details.

---

## Author

Built and maintained by an IT Manager with 20+ years in infrastructure, ERP, and cybersecurity. If a script saves you an hour, it has done its job.
