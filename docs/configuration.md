# Configuration Reference

All scripts read from a central `config.yaml` (Python/Bash) or per-script CSV/JSON files (PowerShell). This document explains every section of the configuration.

## Top-Level Keys

| Key | Type | Default | Purpose |
|-----|------|---------|---------|
| `log_dir` | string | `./logs` | Where each script writes its run log |
| `output_dir` | string | `./reports` | Where CSV reports are written |

## `disk_health`

```yaml
disk_health:
  hosts:
    - name: app01.example.local
      type: linux        # currently only "linux" is supported
      user: itadmin
      key_path: ~/.ssh/id_ed25519
```

| Field | Required | Notes |
|-------|----------|-------|
| `name` | yes | Hostname or IP |
| `type` | yes | `linux` (Windows support via WinRM is planned) |
| `user` | yes | SSH user |
| `key_path` | yes | Path to private key |

## `backup_verification`

```yaml
backup_verification:
  manifest: ./backup_manifest.yaml
  targets:
    - name: erp_db
      path: /backups/erp/
      expected_within_hours: 24
      min_size_mb: 100
```

If `path` is a directory, the newest file is verified. The optional `manifest` is a YAML map of `name -> sha256` for checksum verification.

## `audit_collector`

Per-device entries pulled via Netmiko. See [Netmiko docs](https://github.com/ktbyers/netmiko) for the full list of `device_type` values.

```yaml
audit_collector:
  archive: ./audit-archive
  devices:
    - name: core-sw01
      device_type: cisco_ios
      host: 10.0.0.1
      username: itadmin
      password: ${SWITCH_PASSWORD}
      enable: ${SWITCH_ENABLE}
      command: show logging
```

| Field | Required | Notes |
|-------|----------|-------|
| `device_type` | yes | e.g. `cisco_ios`, `cisco_xe`, `juniper_junos`, `paloalto_panos` |
| `password` / `key_file` | one required | Prefer `key_file` |
| `enable` | optional | Cisco enable secret if needed |
| `command` | optional | Defaults to `show logging` |

## `network_inventory`

```yaml
network_inventory:
  subnets:
    - 10.0.0.0/24
    - 192.168.50.0/24
```

CIDR notation. The script will skip network and broadcast addresses automatically.

## `config_backup`

Same shape as `audit_collector`, but for full running-config dumps. Backups are stored in `./config-archive/<device-name>/`.

## `db_backup`

```yaml
db_backup:
  output_dir: /backups/databases
  retention_days: 14
  targets:
    - name: erp_prod
      engine: mssql        # mssql | mysql | postgres
      host: db01.example.local
      user: backup_user
      password: ${ERP_DB_PASSWORD}
      database: ERP_PROD
```

Backups are placed in `<output_dir>/<name>/` with a timestamped filename. Postgres and MySQL output is gzipped automatically.

## `db_integrity`

Same target shape as `db_backup`. Engines run their native check:

| Engine | Operation |
|--------|-----------|
| mssql | `DBCC CHECKDB` |
| mysql | `CHECK TABLE` per base table |
| postgres | `SELECT COUNT(*)` per table (lightweight smoke test) |

## Secret Handling

The example config uses `${ENV_VAR}` placeholders. To expand them at runtime:

```bash
envsubst < config.yaml > config.runtime.yaml
python scripts/system-health/disk_health_check.py --config config.runtime.yaml
```

Or use a secrets manager (HashiCorp Vault, AWS Secrets Manager, Windows Credential Manager) and load values into the environment before invocation.

**Never** check the resolved `config.runtime.yaml` into git.
