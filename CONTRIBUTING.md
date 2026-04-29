# Contributing

Thanks for considering a contribution. This project values clarity, safety, and practical utility above cleverness. The goal is for every script to be something an IT admin can read in five minutes, trust, and adapt.

## Ground Rules

1. **Readability over cleverness.** A junior admin should be able to understand what a script does without prior context.
2. **No destructive defaults.** Anything that deletes, disables, or modifies must support `-WhatIf` / `--dry-run` and require explicit confirmation in production mode.
3. **No hardcoded credentials, hostnames, or paths.** Read from config files, environment variables, or vaults.
4. **Log everything.** Every script writes a timestamped log of actions taken.
5. **Document at the top.** Every script begins with a header explaining purpose, parameters, and an example.

## Development Workflow

1. Fork the repository.
2. Create a feature branch: `git checkout -b feat/script-name`.
3. Follow the coding standards below.
4. Test in a non-production environment.
5. Open a pull request with a clear description.

## Coding Standards

### PowerShell

- Use approved verbs (`Get-Verb` to check).
- Use `[CmdletBinding()]` and parameters with types and validation.
- Support `-WhatIf` and `-Confirm` for any state-changing function.
- Use `Write-Verbose` for diagnostic output, not `Write-Host`.
- Run scripts through `PSScriptAnalyzer` before submitting.

```powershell
[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'High')]
param(
    [Parameter(Mandatory)]
    [string]$Identity
)
```

### Python

- Target Python 3.9+.
- Follow PEP 8. Use `black` for formatting and `ruff` for linting.
- Use `argparse` for CLI parameters.
- Use `logging`, not `print`, for diagnostic output.
- Add type hints to function signatures.

```python
import argparse
import logging

def main(args: argparse.Namespace) -> int:
    logging.info("Starting task")
    return 0
```

### Bash

- Use `#!/usr/bin/env bash` and `set -euo pipefail`.
- Quote variable expansions: `"$var"`, not `$var`.
- Run through `shellcheck` before submitting.

## Pull Request Checklist

- [ ] Script runs end-to-end in a test environment
- [ ] `-WhatIf` / `--dry-run` mode works as expected
- [ ] No hardcoded credentials or environment-specific values
- [ ] README updated if a new script is added
- [ ] Linter passes (PSScriptAnalyzer / ruff / shellcheck)
- [ ] Header documentation is complete
