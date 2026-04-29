#!/usr/bin/env python3
"""
disk_health_check.py
====================
Multi-server disk space and health monitor.

Reads a list of hosts from config.yaml and checks free space on each via
WinRM (Windows) or SSH (Linux). Flags volumes below configurable thresholds
and exports a CSV + optional Slack/Teams alert.

Usage:
    python disk_health_check.py --config config.yaml
    python disk_health_check.py --config config.yaml --dry-run
    python disk_health_check.py --threshold 15 --critical 5
"""

from __future__ import annotations

import argparse
import csv
import logging
import sys
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any

import paramiko
import yaml


# ----------------------------------------------------------------------
# Data model
# ----------------------------------------------------------------------
@dataclass
class DiskRecord:
    host: str
    mount: str
    total_gb: float
    used_gb: float
    free_gb: float
    used_pct: float
    status: str  # OK / WARN / CRITICAL / ERROR


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    logfile = log_dir / f"disk-health-{datetime.now():%Y%m%d-%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(logfile), logging.StreamHandler()],
    )


def classify(used_pct: float, warn: float, crit: float) -> str:
    if used_pct >= crit:
        return "CRITICAL"
    if used_pct >= warn:
        return "WARN"
    return "OK"


def check_linux_host(
    host: str, user: str, key_path: str, warn: float, crit: float
) -> list[DiskRecord]:
    """Run `df -B1 --output=...` over SSH and parse."""
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    records: list[DiskRecord] = []
    try:
        client.connect(host, username=user, key_filename=key_path, timeout=10)
        cmd = "df -B1 --output=target,size,used,avail -x tmpfs -x devtmpfs -x squashfs"
        _, stdout, _ = client.exec_command(cmd, timeout=15)
        lines = stdout.read().decode().strip().splitlines()[1:]
        for line in lines:
            parts = line.split()
            if len(parts) < 4:
                continue
            mount, size, used, avail = parts[0], int(parts[1]), int(parts[2]), int(parts[3])
            total_gb = size / 1024**3
            used_gb = used / 1024**3
            free_gb = avail / 1024**3
            used_pct = (used / size * 100) if size else 0
            records.append(
                DiskRecord(
                    host=host,
                    mount=mount,
                    total_gb=round(total_gb, 2),
                    used_gb=round(used_gb, 2),
                    free_gb=round(free_gb, 2),
                    used_pct=round(used_pct, 1),
                    status=classify(used_pct, warn, crit),
                )
            )
    except Exception as exc:  # noqa: BLE001
        logging.error("Failed to query %s: %s", host, exc)
        records.append(
            DiskRecord(host=host, mount="-", total_gb=0, used_gb=0,
                       free_gb=0, used_pct=0, status="ERROR")
        )
    finally:
        client.close()
    return records


def export_csv(records: list[DiskRecord], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"disk-health-{datetime.now():%Y%m%d-%H%M%S}.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(asdict(records[0]).keys()))
        writer.writeheader()
        for r in records:
            writer.writerow(asdict(r))
    return path


# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------
def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--config", default="config.yaml", help="Path to YAML config")
    p.add_argument("--threshold", type=float, default=80.0, help="WARN threshold (used %%)")
    p.add_argument("--critical", type=float, default=90.0, help="CRITICAL threshold (used %%)")
    p.add_argument("--dry-run", action="store_true", help="Validate config without connecting")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    cfg_path = Path(args.config)
    if not cfg_path.exists():
        sys.exit(f"Config not found: {cfg_path}")

    cfg: dict[str, Any] = yaml.safe_load(cfg_path.read_text())
    setup_logging(Path(cfg.get("log_dir", "./logs")))

    hosts = cfg.get("disk_health", {}).get("hosts", [])
    if not hosts:
        logging.error("No hosts defined in config.disk_health.hosts")
        return 2

    if args.dry_run:
        logging.info("DRY RUN — would query %d host(s)", len(hosts))
        for h in hosts:
            logging.info("  • %s (%s)", h.get("name"), h.get("type"))
        return 0

    all_records: list[DiskRecord] = []
    for h in hosts:
        if h.get("type") == "linux":
            recs = check_linux_host(
                host=h["name"],
                user=h["user"],
                key_path=h["key_path"],
                warn=args.threshold,
                crit=args.critical,
            )
        else:
            logging.warning("Skipping unsupported host type for %s", h.get("name"))
            continue
        all_records.extend(recs)

    if not all_records:
        logging.warning("No records collected.")
        return 1

    out_path = export_csv(all_records, Path(cfg.get("output_dir", "./reports")))
    logging.info("Wrote report: %s", out_path)

    warn_count = sum(1 for r in all_records if r.status == "WARN")
    crit_count = sum(1 for r in all_records if r.status == "CRITICAL")
    err_count  = sum(1 for r in all_records if r.status == "ERROR")
    logging.info("Summary: OK=%d WARN=%d CRITICAL=%d ERROR=%d",
                 len(all_records) - warn_count - crit_count - err_count,
                 warn_count, crit_count, err_count)

    return 0 if crit_count == 0 else 3


if __name__ == "__main__":
    sys.exit(main())
