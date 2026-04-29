#!/usr/bin/env python3
"""
ping_sweep.py
=============
Fast asynchronous ICMP ping sweep across one or more subnets.

Quicker than nmap for simple "what's up right now" checks. Supports CIDR
ranges and IP lists. Outputs a CSV of (ip, hostname, alive, rtt_ms).

Usage:
    python ping_sweep.py 192.168.1.0/24
    python ping_sweep.py 10.0.0.0/24 10.0.1.0/24 --output sweep.csv
    python ping_sweep.py --file targets.txt --concurrency 50

Note: ICMP ping requires raw socket privileges on most systems.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import ipaddress
import socket
import sys
from datetime import datetime
from pathlib import Path

try:
    from icmplib import async_ping
except ImportError:
    sys.exit("Install dependency: pip install icmplib")


async def probe(ip: str, timeout: float, count: int) -> dict:
    try:
        host = await async_ping(ip, count=count, timeout=timeout, privileged=False)
        try:
            hostname = socket.gethostbyaddr(ip)[0]
        except (socket.herror, socket.gaierror):
            hostname = ""
        return {
            "ip":       ip,
            "hostname": hostname,
            "alive":    host.is_alive,
            "rtt_ms":   round(host.avg_rtt, 2) if host.is_alive else "",
            "loss_pct": round(host.packet_loss * 100, 1),
        }
    except Exception as exc:  # noqa: BLE001
        return {"ip": ip, "hostname": "", "alive": False, "rtt_ms": "", "loss_pct": 100, "error": str(exc)}


async def sweep(targets: list[str], concurrency: int, timeout: float, count: int) -> list[dict]:
    sem = asyncio.Semaphore(concurrency)

    async def bound(ip: str) -> dict:
        async with sem:
            return await probe(ip, timeout, count)

    return await asyncio.gather(*(bound(ip) for ip in targets))


def expand_targets(args: argparse.Namespace) -> list[str]:
    out: list[str] = []
    if args.file:
        out += [line.strip() for line in Path(args.file).read_text().splitlines()
                if line.strip() and not line.startswith("#")]
    for token in args.targets:
        try:
            net = ipaddress.ip_network(token, strict=False)
            out += [str(ip) for ip in net.hosts()]
        except ValueError:
            out.append(token)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("targets", nargs="*", help="CIDR ranges or single IPs")
    parser.add_argument("--file", help="File with one IP/CIDR per line")
    parser.add_argument("--output", help="CSV output path")
    parser.add_argument("--concurrency", type=int, default=64)
    parser.add_argument("--timeout", type=float, default=1.0)
    parser.add_argument("--count", type=int, default=2)
    args = parser.parse_args()

    targets = expand_targets(args)
    if not targets:
        sys.exit("No targets provided. Pass CIDR/IP arguments or --file.")

    print(f"Sweeping {len(targets)} target(s) with concurrency={args.concurrency}...", file=sys.stderr)

    results = asyncio.run(sweep(targets, args.concurrency, args.timeout, args.count))
    alive = [r for r in results if r["alive"]]

    out_path = Path(args.output) if args.output else \
        Path("reports") / f"ping-sweep-{datetime.now():%Y%m%d-%H%M%S}.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["ip", "hostname", "alive", "rtt_ms", "loss_pct"])
        writer.writeheader()
        for r in results:
            writer.writerow({k: r.get(k, "") for k in writer.fieldnames})

    print(f"Alive: {len(alive)}/{len(results)}  →  {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
