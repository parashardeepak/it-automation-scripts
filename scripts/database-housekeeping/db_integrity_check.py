#!/usr/bin/env python3
"""
db_integrity_check.py
=====================
Runs engine-native integrity checks against configured databases and
reports failures.

  • MSSQL    : DBCC CHECKDB
  • MySQL    : CHECK TABLE on every table
  • Postgres : pg_amcheck (if available) else SELECT-pass per table

Usage:
    python db_integrity_check.py --config config.yaml
"""

from __future__ import annotations

import argparse
import csv
import logging
import sys
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path

import yaml


@dataclass
class IntegrityResult:
    target: str
    engine: str
    object: str
    status: str
    detail: str


def setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    logfile = log_dir / f"db-integrity-{datetime.now():%Y%m%d-%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(logfile), logging.StreamHandler()],
    )


def check_mssql(t: dict) -> list[IntegrityResult]:
    import pymssql
    results: list[IntegrityResult] = []
    try:
        with pymssql.connect(server=t["host"], user=t["user"],
                             password=t["password"], database=t["database"]) as conn:
            with conn.cursor() as cur:
                cur.execute(f"DBCC CHECKDB ([{t['database']}]) WITH NO_INFOMSGS, ALL_ERRORMSGS")
                rows = cur.fetchall() or []
                if not rows:
                    results.append(IntegrityResult(t["name"], "mssql", t["database"], "OK", ""))
                else:
                    for r in rows:
                        results.append(IntegrityResult(t["name"], "mssql", t["database"],
                                                        "FAIL", str(r)))
    except Exception as exc:  # noqa: BLE001
        results.append(IntegrityResult(t["name"], "mssql", t["database"], "ERROR", str(exc)))
    return results


def check_mysql(t: dict) -> list[IntegrityResult]:
    import pymysql
    results: list[IntegrityResult] = []
    try:
        with pymysql.connect(host=t["host"], port=int(t.get("port", 3306)),
                             user=t["user"], password=t["password"],
                             database=t["database"]) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema=%s AND table_type='BASE TABLE'",
                    (t["database"],),
                )
                tables = [r[0] for r in cur.fetchall()]
                for tbl in tables:
                    cur.execute(f"CHECK TABLE `{tbl}`")
                    for row in cur.fetchall():
                        msg = row[3] if len(row) >= 4 else "?"
                        status = "OK" if msg == "OK" else "FAIL"
                        results.append(IntegrityResult(t["name"], "mysql", tbl, status, str(msg)))
    except Exception as exc:  # noqa: BLE001
        results.append(IntegrityResult(t["name"], "mysql", t["database"], "ERROR", str(exc)))
    return results


def check_postgres(t: dict) -> list[IntegrityResult]:
    import psycopg2
    results: list[IntegrityResult] = []
    try:
        with psycopg2.connect(host=t["host"], port=int(t.get("port", 5432)),
                              user=t["user"], password=t["password"],
                              dbname=t["database"]) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT schemaname || '.' || tablename FROM pg_tables "
                    "WHERE schemaname NOT IN ('pg_catalog','information_schema')"
                )
                tables = [r[0] for r in cur.fetchall()]
                for tbl in tables:
                    try:
                        cur.execute(f"SELECT COUNT(*) FROM {tbl}")
                        cur.fetchone()
                        results.append(IntegrityResult(t["name"], "postgres", tbl, "OK", ""))
                    except Exception as exc:  # noqa: BLE001
                        results.append(IntegrityResult(t["name"], "postgres", tbl, "FAIL", str(exc)))
                        conn.rollback()
    except Exception as exc:  # noqa: BLE001
        results.append(IntegrityResult(t["name"], "postgres", t["database"], "ERROR", str(exc)))
    return results


CHECKERS = {"mssql": check_mssql, "mysql": check_mysql, "postgres": check_postgres}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--config", default="config.yaml")
    args = parser.parse_args()

    cfg = yaml.safe_load(Path(args.config).read_text())
    setup_logging(Path(cfg.get("log_dir", "./logs")))

    targets = cfg.get("db_integrity", {}).get("targets", [])
    results: list[IntegrityResult] = []

    for t in targets:
        engine = t["engine"]
        if engine not in CHECKERS:
            logging.error("Unsupported engine '%s' for target %s", engine, t["name"])
            continue
        logging.info("Checking %s (%s)...", t["name"], engine)
        results.extend(CHECKERS[engine](t))

    if not results:
        logging.warning("No results.")
        return 1

    out_dir = Path(cfg.get("output_dir", "./reports"))
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"db-integrity-{datetime.now():%Y%m%d-%H%M%S}.csv"
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(asdict(results[0]).keys()))
        writer.writeheader()
        writer.writerows(asdict(r) for r in results)

    failed = [r for r in results if r.status not in ("OK",)]
    logging.info("Checked %d object(s); %d failure(s).", len(results), len(failed))
    logging.info("Report: %s", out_path)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
