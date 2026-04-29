#!/usr/bin/env python3
"""
audit_log_collector.py
======================
Centralizes audit/security logs from network devices and Linux servers.

Connects to each device over SSH and pulls the relevant log file or runs
the device-specific log command (e.g. `show logging` for Cisco). Writes
each output to a timestamped folder for centralized retention.

Usage:
    python audit_log_collector.py --config config.yaml
    python audit_log_collector.py --config config.yaml --dry-run
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

import yaml
from netmiko import ConnectHandler


def setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    logfile = log_dir / f"audit-collector-{datetime.now():%Y%m%d-%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(logfile), logging.StreamHandler()],
    )


def collect_from_device(device: dict, archive_root: Path) -> bool:
    """Pull the configured log command output from a network device."""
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
    cmd = device.get("command", "show logging")

    try:
        with ConnectHandler(**conn_params) as conn:
            if device.get("enable"):
                conn.enable()
            output = conn.send_command(cmd, read_timeout=60)
    except Exception as exc:  # noqa: BLE001
        logging.error("Could not collect from %s: %s", name, exc)
        return False

    out_dir = archive_root / datetime.now().strftime("%Y-%m-%d")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{name}.log"
    out_path.write_text(output, encoding="utf-8")
    logging.info("Collected %d bytes from %s -> %s", len(output), name, out_path)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    cfg = yaml.safe_load(Path(args.config).read_text())
    setup_logging(Path(cfg.get("log_dir", "./logs")))

    devices = cfg.get("audit_collector", {}).get("devices", [])
    archive = Path(cfg.get("audit_collector", {}).get("archive", "./audit-archive"))

    if args.dry_run:
        logging.info("DRY RUN — would collect from %d device(s):", len(devices))
        for d in devices:
            logging.info("  • %s [%s] cmd=%s", d["name"], d.get("device_type"),
                         d.get("command", "show logging"))
        return 0

    success = sum(collect_from_device(d, archive) for d in devices)
    logging.info("Collected from %d/%d device(s).", success, len(devices))
    return 0 if success == len(devices) else 1


if __name__ == "__main__":
    sys.exit(main())
