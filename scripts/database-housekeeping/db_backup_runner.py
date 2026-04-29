#!/usr/bin/env python3
"""
db_backup_runner.py
===================
Scheduled backup runner for MSSQL, MySQL, and PostgreSQL databases.

Reads database targets from config.yaml and invokes the appropriate native
backup tool (sqlcmd, mysqldump, pg_dump). Handles compression, retention,
and produces a per-run report indicating success/failure of each target.

Usage:
    python db_backup_runner.py --config config.yaml
    python db_backup_runner.py --config config.yaml --dry-run
    python db_backup_runner.py --config config.yaml --target erp_prod
"""

from __future__ import annotations

import argparse
import csv
import gzip
import logging
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from pathlib import Path

import yaml


@dataclass
class BackupResult:
    target: str
    engine: str
    file: str
    size_mb: float
    duration_sec: float
    status: str
    notes: str


def setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    logfile = log_dir / f"db-backup-{datetime.now():%Y%m%d-%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(logfile), logging.StreamHandler()],
    )


def run(cmd: list[str], env: dict | None = None) -> tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return proc.returncode, (proc.stderr or proc.stdout)


def gzip_file(src: Path) -> Path:
    dst = src.with_suffix(src.suffix + ".gz")
    with src.open("rb") as fin, gzip.open(dst, "wb", compresslevel=6) as fout:
        shutil.copyfileobj(fin, fout)
    src.unlink()
    return dst


def backup_postgres(t: dict, out_dir: Path) -> BackupResult:
    name = t["name"]
    out_file = out_dir / f"{name}-{datetime.now():%Y%m%d-%H%M%S}.sql"
    env = os.environ.copy()
    env["PGPASSWORD"] = t["password"]

    cmd = [
        "pg_dump", "-h", t["host"], "-p", str(t.get("port", 5432)),
        "-U", t["user"], "-F", "p", "-f", str(out_file), t["database"],
    ]
    start = datetime.now()
    rc, err = run(cmd, env)
    duration = (datetime.now() - start).total_seconds()
    if rc != 0:
        return BackupResult(name, "postgres", "", 0, duration, "FAIL", err.strip()[:500])
    final = gzip_file(out_file)
    return BackupResult(name, "postgres", str(final), round(final.stat().st_size / 1024**2, 2),
                        duration, "OK", "")


def backup_mysql(t: dict, out_dir: Path) -> BackupResult:
    name = t["name"]
    out_file = out_dir / f"{name}-{datetime.now():%Y%m%d-%H%M%S}.sql"
    cmd = [
        "mysqldump", "-h", t["host"], "-P", str(t.get("port", 3306)),
        "-u", t["user"], f"-p{t['password']}", "--single-transaction",
        "--routines", "--triggers", t["database"],
    ]
    start = datetime.now()
    with out_file.open("w") as fh:
        proc = subprocess.run(cmd, stdout=fh, stderr=subprocess.PIPE, text=True)
    duration = (datetime.now() - start).total_seconds()
    if proc.returncode != 0:
        return BackupResult(name, "mysql", "", 0, duration, "FAIL", proc.stderr.strip()[:500])
    final = gzip_file(out_file)
    return BackupResult(name, "mysql", str(final), round(final.stat().st_size / 1024**2, 2),
                        duration, "OK", "")


def backup_mssql(t: dict, out_dir: Path) -> BackupResult:
    name = t["name"]
    out_file = out_dir / f"{name}-{datetime.now():%Y%m%d-%H%M%S}.bak"
    query = (
        f"BACKUP DATABASE [{t['database']}] TO DISK = N'{out_file}' "
        f"WITH FORMAT, COMPRESSION, INIT, NAME = N'{name} full backup';"
    )
    cmd = [
        "sqlcmd", "-S", t["host"], "-U", t["user"], "-P", t["password"],
        "-d", "master", "-Q", query,
    ]
    start = datetime.now()
    rc, err = run(cmd)
    duration = (datetime.now() - start).total_seconds()
    if rc != 0 or not out_file.exists():
        return BackupResult(name, "mssql", "", 0, duration, "FAIL", err.strip()[:500])
    return BackupResult(name, "mssql", str(out_file),
                        round(out_file.stat().st_size / 1024**2, 2), duration, "OK", "")


ENGINES = {"postgres": backup_postgres, "mysql": backup_mysql, "mssql": backup_mssql}


def cleanup_old(out_dir: Path, retention_days: int) -> int:
    """Delete backups older than retention_days."""
    cutoff = datetime.now() - timedelta(days=retention_days)
    removed = 0
    for f in out_dir.glob("*"):
        if f.is_file() and datetime.fromtimestamp(f.stat().st_mtime) < cutoff:
            f.unlink()
            removed += 1
    return removed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--target", help="Only back up the named target")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    cfg = yaml.safe_load(Path(args.config).read_text())
    setup_logging(Path(cfg.get("log_dir", "./logs")))

    targets = cfg.get("db_backup", {}).get("targets", [])
    out_root = Path(cfg.get("db_backup", {}).get("output_dir", "./db-backups"))
    retention = int(cfg.get("db_backup", {}).get("retention_days", 14))

    if args.target:
        targets = [t for t in targets if t["name"] == args.target]
        if not targets:
            sys.exit(f"No target named '{args.target}' found.")

    if args.dry_run:
        logging.info("DRY RUN — would back up %d target(s):", len(targets))
        for t in targets:
            logging.info("  • %s [%s] %s/%s", t["name"], t["engine"], t["host"], t["database"])
        return 0

    results: list[BackupResult] = []
    for t in targets:
        out_dir = out_root / t["name"]
        out_dir.mkdir(parents=True, exist_ok=True)
        engine = t["engine"]
        if engine not in ENGINES:
            logging.error("Unsupported engine '%s' for target %s", engine, t["name"])
            continue
        logging.info("Backing up %s (%s)...", t["name"], engine)
        res = ENGINES[engine](t, out_dir)
        results.append(res)
        if res.status == "OK":
            logging.info("  OK  %s (%.1f MB in %.1fs)", res.file, res.size_mb, res.duration_sec)
        else:
            logging.error("  FAIL %s — %s", t["name"], res.notes)

        # Cleanup
        removed = cleanup_old(out_dir, retention)
        if removed:
            logging.info("  Cleaned %d backup(s) older than %d days", removed, retention)

    # Report
    out_dir = Path(cfg.get("output_dir", "./reports"))
    out_dir.mkdir(parents=True, exist_ok=True)
    report = out_dir / f"db-backup-report-{datetime.now():%Y%m%d-%H%M%S}.csv"
    with report.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(asdict(results[0]).keys()) if results else
                                ["target", "engine", "file", "size_mb", "duration_sec", "status", "notes"])
        writer.writeheader()
        writer.writerows(asdict(r) for r in results)
    logging.info("Report: %s", report)

    failed = [r for r in results if r.status != "OK"]
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
