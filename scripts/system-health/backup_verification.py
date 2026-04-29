#!/usr/bin/env python3
"""
backup_verification.py
======================
Verifies that scheduled backups completed successfully.

Checks each configured backup target for:
  • A backup file modified within the expected window (default 24h)
  • Minimum file size (catches zero-byte backups)
  • Optional checksum verification against a manifest

Usage:
    python backup_verification.py --config config.yaml
    python backup_verification.py --config config.yaml --dry-run
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import logging
import sys
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from pathlib import Path

import yaml


@dataclass
class BackupRecord:
    name: str
    path: str
    expected_within_hours: int
    last_modified: str
    size_mb: float
    age_hours: float
    status: str
    notes: str


def setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    logfile = log_dir / f"backup-verify-{datetime.now():%Y%m%d-%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(logfile), logging.StreamHandler()],
    )


def sha256sum(path: Path, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def verify_target(target: dict, manifest: dict[str, str] | None) -> BackupRecord:
    name = target["name"]
    path = Path(target["path"])
    expected_hours = int(target.get("expected_within_hours", 24))
    min_size_mb = float(target.get("min_size_mb", 1))

    notes: list[str] = []
    status = "OK"

    if not path.exists():
        return BackupRecord(name, str(path), expected_hours, "-", 0, 0, "MISSING", "Path not found")

    # If path is a directory, find the newest file
    if path.is_dir():
        candidates = sorted(path.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not candidates:
            return BackupRecord(name, str(path), expected_hours, "-", 0, 0, "MISSING", "Directory empty")
        path = candidates[0]
        notes.append(f"Newest file: {path.name}")

    stat = path.stat()
    mtime = datetime.fromtimestamp(stat.st_mtime)
    age = datetime.now() - mtime
    size_mb = stat.st_size / 1024**2

    if age > timedelta(hours=expected_hours):
        status = "STALE"
        notes.append(f"Age {age.total_seconds()/3600:.1f}h exceeds {expected_hours}h")

    if size_mb < min_size_mb:
        status = "TOO_SMALL"
        notes.append(f"Size {size_mb:.1f}MB below minimum {min_size_mb}MB")

    if manifest and name in manifest:
        actual = sha256sum(path)
        if actual != manifest[name]:
            status = "CHECKSUM_FAIL"
            notes.append("Checksum mismatch")
        else:
            notes.append("Checksum verified")

    return BackupRecord(
        name=name,
        path=str(path),
        expected_within_hours=expected_hours,
        last_modified=mtime.isoformat(timespec="seconds"),
        size_mb=round(size_mb, 1),
        age_hours=round(age.total_seconds() / 3600, 1),
        status=status,
        notes="; ".join(notes),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    cfg_path = Path(args.config)
    if not cfg_path.exists():
        sys.exit(f"Config not found: {cfg_path}")
    cfg = yaml.safe_load(cfg_path.read_text())

    setup_logging(Path(cfg.get("log_dir", "./logs")))
    targets = cfg.get("backup_verification", {}).get("targets", [])
    manifest_path = cfg.get("backup_verification", {}).get("manifest")
    manifest = yaml.safe_load(Path(manifest_path).read_text()) if manifest_path else None

    if args.dry_run:
        logging.info("DRY RUN — would verify %d target(s)", len(targets))
        for t in targets:
            logging.info("  • %s -> %s", t["name"], t["path"])
        return 0

    records = [verify_target(t, manifest) for t in targets]

    out_dir = Path(cfg.get("output_dir", "./reports"))
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"backup-verification-{datetime.now():%Y%m%d-%H%M%S}.csv"
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(asdict(records[0]).keys()))
        writer.writeheader()
        writer.writerows(asdict(r) for r in records)

    failed = [r for r in records if r.status != "OK"]
    logging.info("Verified %d backup target(s); %d failure(s).", len(records), len(failed))
    for r in failed:
        logging.warning("FAIL: %s -> %s (%s)", r.name, r.status, r.notes)
    logging.info("Report: %s", out_path)

    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
