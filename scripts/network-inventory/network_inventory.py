#!/usr/bin/env python3
"""
network_inventory.py
====================
Discovers live hosts on configured subnets, identifies open ports, and
attempts OS fingerprinting via nmap. Exports a structured CSV inventory.

Designed to be run weekly to detect new (potentially unauthorized) devices
on the network and to maintain an up-to-date asset inventory.

Usage:
    python network_inventory.py --subnet 192.168.1.0/24
    python network_inventory.py --config config.yaml
    python network_inventory.py --config config.yaml --dry-run

Requires: nmap installed on the host running this script.
"""

from __future__ import annotations

import argparse
import csv
import logging
import sys
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path

import nmap
import yaml


@dataclass
class HostRecord:
    ip: str
    hostname: str
    mac: str
    vendor: str
    state: str
    os_guess: str
    open_ports: str
    discovered_at: str


DEFAULT_PORTS = "22,23,25,53,80,135,139,389,443,445,636,3306,3389,5432,5900,8080,8443"


def setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    logfile = log_dir / f"net-inventory-{datetime.now():%Y%m%d-%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(logfile), logging.StreamHandler()],
    )


def scan_subnet(subnet: str, ports: str, os_detect: bool) -> list[HostRecord]:
    scanner = nmap.PortScanner()
    args = f"-sS -T4 -p {ports} --open"
    if os_detect:
        args = "-O " + args
    logging.info("Scanning %s with args: %s", subnet, args)

    try:
        scanner.scan(hosts=subnet, arguments=args)
    except Exception as exc:  # noqa: BLE001
        logging.error("nmap scan failed for %s: %s", subnet, exc)
        return []

    records: list[HostRecord] = []
    now = datetime.now().isoformat(timespec="seconds")
    for ip in scanner.all_hosts():
        host = scanner[ip]
        addresses = host.get("addresses", {})
        vendor = host.get("vendor", {})

        os_guess = ""
        if os_detect and host.get("osmatch"):
            os_guess = host["osmatch"][0]["name"]

        open_ports: list[str] = []
        for proto in host.all_protocols():
            for port, info in host[proto].items():
                if info["state"] == "open":
                    svc = info.get("name", "")
                    open_ports.append(f"{port}/{proto}({svc})")

        records.append(
            HostRecord(
                ip=ip,
                hostname=host.hostname() or "",
                mac=addresses.get("mac", ""),
                vendor=next(iter(vendor.values()), "") if vendor else "",
                state=host.state(),
                os_guess=os_guess,
                open_ports=", ".join(open_ports),
                discovered_at=now,
            )
        )
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--subnet", help="Override config; e.g. 10.0.0.0/24")
    parser.add_argument("--ports", default=DEFAULT_PORTS, help="Comma-separated ports to probe")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--no-os", action="store_true", help="Skip OS fingerprinting (faster)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.subnet:
        cfg = {"network_inventory": {"subnets": [args.subnet]}}
    else:
        cfg_path = Path(args.config)
        if not cfg_path.exists():
            sys.exit(f"Config not found: {cfg_path} (or pass --subnet)")
        cfg = yaml.safe_load(cfg_path.read_text())

    setup_logging(Path(cfg.get("log_dir", "./logs")))
    subnets = cfg.get("network_inventory", {}).get("subnets", [])

    if args.dry_run:
        logging.info("DRY RUN — would scan %d subnet(s):", len(subnets))
        for s in subnets:
            logging.info("  • %s", s)
        return 0

    if not subnets:
        logging.error("No subnets configured.")
        return 2

    all_records: list[HostRecord] = []
    for subnet in subnets:
        all_records.extend(scan_subnet(subnet, args.ports, os_detect=not args.no_os))

    out_dir = Path(cfg.get("output_dir", "./reports"))
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"network-inventory-{datetime.now():%Y%m%d-%H%M%S}.csv"

    if all_records:
        with out_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(asdict(all_records[0]).keys()))
            writer.writeheader()
            writer.writerows(asdict(r) for r in all_records)
        logging.info("Discovered %d host(s). Report: %s", len(all_records), out_path)
    else:
        logging.warning("No hosts discovered.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
