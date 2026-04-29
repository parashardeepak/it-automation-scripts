#!/usr/bin/env python3
"""
send_email_report.py
====================
Sends an HTML email report with optional attachments via SMTP.

Designed to be invoked at the end of other scripts in this repo to deliver
their CSV outputs to the IT mailing list. Supports plain SMTP, STARTTLS,
and SMTPS. Credentials come from environment variables, never the config.

Environment variables (preferred):
    SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM

Usage:
    python send_email_report.py --to ops@example.com \\
        --subject "Daily disk health" \\
        --template templates/disk_health.html \\
        --attach reports/disk-health-*.csv
"""

from __future__ import annotations

import argparse
import glob
import logging
import os
import smtplib
import ssl
import sys
from email.message import EmailMessage
from pathlib import Path


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")


def render_body(template_path: Path | None, fallback: str) -> tuple[str, str | None]:
    """Return (text_body, html_body)."""
    if template_path and template_path.exists():
        html = template_path.read_text(encoding="utf-8")
        text = "Please view this email in HTML format."
        return text, html
    return fallback, None


def build_message(args: argparse.Namespace, sender: str) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = args.subject
    msg["From"]    = sender
    msg["To"]      = ", ".join(args.to)
    if args.cc:
        msg["Cc"] = ", ".join(args.cc)

    fallback = args.body or f"Automated report: {args.subject}"
    text, html = render_body(Path(args.template) if args.template else None, fallback)
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")

    # Attachments (supports globs)
    files: list[Path] = []
    for pattern in args.attach or []:
        files.extend(Path(p) for p in glob.glob(pattern))

    for f in files:
        if not f.exists():
            logging.warning("Skipping missing attachment: %s", f)
            continue
        ctype = "application/octet-stream"
        if f.suffix.lower() == ".csv":
            ctype = "text/csv"
        elif f.suffix.lower() == ".html":
            ctype = "text/html"
        elif f.suffix.lower() == ".pdf":
            ctype = "application/pdf"
        maintype, subtype = ctype.split("/", 1)
        msg.add_attachment(f.read_bytes(), maintype=maintype, subtype=subtype, filename=f.name)
        logging.info("Attached %s (%d bytes)", f.name, f.stat().st_size)

    return msg


def send(msg: EmailMessage) -> None:
    host = os.environ.get("SMTP_HOST", "localhost")
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")
    use_ssl = os.environ.get("SMTP_SSL", "0") == "1"

    context = ssl.create_default_context()

    if use_ssl:
        with smtplib.SMTP_SSL(host, port, context=context) as srv:
            if user:
                srv.login(user, password)
            srv.send_message(msg)
    else:
        with smtplib.SMTP(host, port) as srv:
            srv.ehlo()
            try:
                srv.starttls(context=context)
                srv.ehlo()
            except smtplib.SMTPNotSupportedError:
                logging.warning("Server does not support STARTTLS; sending in cleartext.")
            if user:
                srv.login(user, password)
            srv.send_message(msg)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--to", required=True, nargs="+")
    parser.add_argument("--cc", nargs="+")
    parser.add_argument("--subject", required=True)
    parser.add_argument("--body", help="Plain-text body")
    parser.add_argument("--template", help="HTML template file")
    parser.add_argument("--attach", nargs="+", help="One or more file paths (globs ok)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    setup_logging()

    sender = os.environ.get("SMTP_FROM")
    if not sender:
        sys.exit("Set SMTP_FROM environment variable.")

    msg = build_message(args, sender)

    if args.dry_run:
        logging.info("DRY RUN — would send to: %s", msg["To"])
        logging.info("Subject: %s", msg["Subject"])
        return 0

    send(msg)
    logging.info("Sent '%s' to %s", args.subject, msg["To"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
