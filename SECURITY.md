# Security Policy

## Reporting a Vulnerability

If you discover a security issue in any of these scripts — particularly something that could leak credentials, escalate privileges, or facilitate unauthorised access — please **do not** open a public GitHub issue.

Instead, contact the maintainer privately:

- Open a GitHub Security Advisory on this repository (Settings → Security → Advisories), or
- Email the maintainer (see profile)

Please include:

- Affected script path
- A description of the issue
- Steps to reproduce
- The version / commit hash where you observed it
- Suggested mitigation if you have one

## Response

- Acknowledgement within **3 business days**
- Initial assessment within **7 business days**
- Coordinated disclosure once a fix is available

## Scope

In scope:

- Hardcoded secrets in scripts
- Insecure default behaviour (e.g. accepting any TLS certificate)
- Privilege escalation paths
- Logic errors that could cause data loss

Out of scope:

- Vulnerabilities in third-party dependencies — please report those upstream
- Issues in user environments unrelated to the scripts themselves

## Defensive Practices in This Repository

- All scripts read credentials from environment variables, key files, or vaults
- Destructive operations require `-WhatIf` / `--dry-run` and confirmation
- All actions are logged with timestamps
- CI runs CodeQL and linter checks on every push
