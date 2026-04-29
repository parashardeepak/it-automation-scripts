#!/usr/bin/env python3
"""
slack_notifier.py
=================
Sends formatted alert messages to Slack using an incoming-webhook URL.

Reads the webhook from the SLACK_WEBHOOK environment variable. Supports
severity-based colour coding via Slack attachments and optional fields.

Usage:
    python slack_notifier.py --title "Patch run complete" \\
        --message "248 servers updated, 3 failed." --severity warning

    echo "Backup OK" | python slack_notifier.py --title "Nightly backup" --stdin
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import socket
import sys
from datetime import datetime

import requests


COLOURS = {
    "info":     "#2196F3",
    "good":     "#36A64F",
    "warning":  "#F2C744",
    "critical": "#D32F2F",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--title", required=True)
    parser.add_argument("--message", help="Main body text")
    parser.add_argument("--stdin", action="store_true", help="Read body from stdin")
    parser.add_argument("--severity", choices=COLOURS.keys(), default="info")
    parser.add_argument("--source", default=socket.gethostname())
    parser.add_argument("--field", action="append", default=[],
                        help="Extra field as 'name=value' (repeatable)")
    parser.add_argument("--webhook", default=os.environ.get("SLACK_WEBHOOK"))
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    if not args.webhook:
        sys.exit("No webhook URL. Set SLACK_WEBHOOK or pass --webhook.")

    body = args.message
    if args.stdin and not body:
        body = sys.stdin.read().strip()
    if not body:
        sys.exit("Provide --message or use --stdin.")

    fields = [{"title": "Source", "value": args.source, "short": True},
              {"title": "Time",
               "value": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
               "short": True}]
    for f in args.field:
        if "=" not in f:
            continue
        name, value = f.split("=", 1)
        fields.append({"title": name.strip(), "value": value.strip(), "short": True})

    payload = {
        "attachments": [
            {
                "color":      COLOURS[args.severity],
                "title":      args.title,
                "text":       body,
                "fields":     fields,
                "footer":     "IT Automation Scripts",
                "ts":         int(datetime.now().timestamp()),
            }
        ]
    }

    resp = requests.post(args.webhook, data=json.dumps(payload),
                         headers={"Content-Type": "application/json"}, timeout=10)
    if resp.status_code != 200:
        logging.error("Slack webhook returned %s: %s", resp.status_code, resp.text)
        return 1
    logging.info("Slack notification sent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
