#!/usr/bin/env python3
"""
cisco_config_backup.py
======================
Pulls and version-controls running configurations from Cisco IOS, IOS-XE,
NX-OS, and other Netmiko-supported network devices.

Each device's running-config is saved with a timestamped filename and
optionally committed to a local git repository so changes can be reviewed
over time. Designed to run nightly via cron / scheduled task.

Usage:
    python cisco_config_backup.py --config config.yaml
    python cisco_config_backup.py --config config.yaml --dry-run
    python cisco_config_backup.py --config config.yaml --git-commit
"""

from __future__ import annotations

import argparse
import logging
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import yaml
from netmiko import ConnectHandler


def setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    logfile = log_dir / f"config-backup-{datetime.now():%Y%m%d-%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(logfile), logging.StreamHandler()],
    )


def backup_device(device: dict, archive_root: Path) -> Path | None:
    name = device["name"]
    conn_params = {
        "device_type": device["device_type"],
        "host":        device["host"],
        "username":    device["username"],
        "password":    device.get("password"),
        "key_file":    device.get("key_file"),
        "secret":      device.get("enable"),
        "timeout":     30,
    }
    conn_params = {k: v for k, v in conn_params.items() if v is not None}

    try:
        with ConnectHandler(**conn_params) as conn:
            if device.get("enable"):
                conn.enable()
            output = conn.send_command("show running-config", read_timeout=120)
    except Exception as exc:  # noqa: BLE001
        logging.error("Backup failed for %s: %s", name, exc)
        return None

    device_dir = archive_root / name
    device_dir.mkdir(parents=True, exist_ok=True)

    # Stable "latest" file (for git diff readability) plus dated copy
    latest = device_dir / "running-config.txt"
    dated  = device_dir / f"running-config-{datetime.now():%Y%m%d-%H%M%S}.txt"
    latest.write_text(output, encoding="utf-8")
    dated.write_text(output, encoding="utf-8")
    logging.info("Backed up %s (%d bytes)", name, len(output))
    return latest


def git_commit(repo_root: Path, message: str) -> None:
    try:
        subprocess.run(["git", "-C", str(repo_root), "add", "."], check=True)
        result = subprocess.run(
            ["git", "-C", str(repo_root), "commit", "-m", message],
            capture_output=True, text=True
        )
        if result.returncode == 0:
            logging.info("Git commit: %s", message)
        else:
            logging.info("Git: %s", result.stdout.strip() or result.stderr.strip())
    except FileNotFoundError:
        logging.warning("git not found; skipping commit")
    except subprocess.CalledProcessError as exc:
        logging.error("git command failed: %s", exc)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--git-commit", action="store_true",
                        help="Commit changes to a local git repo at the archive root")
    args = parser.parse_args()

    cfg = yaml.safe_load(Path(args.config).read_text())
    setup_logging(Path(cfg.get("log_dir", "./logs")))

    devices = cfg.get("config_backup", {}).get("devices", [])
    archive = Path(cfg.get("config_backup", {}).get("archive", "./config-archive"))

    if args.dry_run:
        logging.info("DRY RUN — would back up %d device(s):", len(devices))
        for d in devices:
            logging.info("  • %s [%s] %s", d["name"], d.get("device_type"), d["host"])
        return 0

    success = 0
    for d in devices:
        if backup_device(d, archive):
            success += 1

    logging.info("Backup complete: %d/%d device(s)", success, len(devices))

    if args.git_commit and (archive / ".git").exists():
        git_commit(archive, f"Config backup {datetime.now():%Y-%m-%d %H:%M}")

    return 0 if success == len(devices) else 1


if __name__ == "__main__":
    sys.exit(main())
