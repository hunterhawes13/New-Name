"""Configuration dataclass and CLI argument parsing for icloud_to_pdf."""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass, field
from typing import Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


@dataclass
class Config:
    username: str
    password: str
    mailbox: str = "INBOX"
    date_from: Optional[str] = None   # "YYYY-MM-DD"
    date_to: Optional[str] = None     # "YYYY-MM-DD"
    search_term: Optional[str] = None
    recent_n: Optional[int] = None
    output_dir: str = "./output"
    save_attachments: bool = False
    list_mailboxes: bool = False
    merge_output: bool = False
    max_workers: int = 4


def parse_args() -> Config:
    parser = argparse.ArgumentParser(
        description="Download iCloud emails and save as PDFs.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List all mailboxes
  python icloud_to_pdf.py --list-mailboxes

  # Fetch 10 most recent emails from INBOX
  python icloud_to_pdf.py --recent 10

  # Date range from a specific folder
  python icloud_to_pdf.py --mailbox Receipts --date-from 2025-01-01 --date-to 2025-03-31

  # Keyword search with attachments saved
  python icloud_to_pdf.py --search invoice --save-attachments

  # Merge all into one PDF for easy Claude upload
  python icloud_to_pdf.py --recent 20 --merge --output-dir ~/Desktop/emails

Credentials:
  Set ICLOUD_USERNAME and ICLOUD_PASSWORD in a .env file,
  or pass --username / --password on the command line.
  iCloud requires an app-specific password if 2FA is enabled.
  Generate one at: appleid.apple.com > Sign-In and Security > App-Specific Passwords
""",
    )

    parser.add_argument("--username", "-u", default=os.getenv("ICLOUD_USERNAME"),
                        help="iCloud Apple ID email (or set ICLOUD_USERNAME env var)")
    parser.add_argument("--password", "-p", default=os.getenv("ICLOUD_PASSWORD"),
                        help="iCloud app-specific password (or set ICLOUD_PASSWORD env var)")
    parser.add_argument("--mailbox", "-m", default="INBOX",
                        help="IMAP mailbox/folder name (default: INBOX)")
    parser.add_argument("--date-from", dest="date_from", metavar="YYYY-MM-DD",
                        help="Fetch emails on or after this date")
    parser.add_argument("--date-to", dest="date_to", metavar="YYYY-MM-DD",
                        help="Fetch emails before this date")
    parser.add_argument("--search", dest="search_term", metavar="TERM",
                        help="Filter emails containing this text")
    parser.add_argument("--recent", dest="recent_n", type=int, metavar="N",
                        help="Fetch the N most recent emails")
    parser.add_argument("--output-dir", dest="output_dir", default="./output",
                        help="Directory to save PDFs (default: ./output)")
    parser.add_argument("--save-attachments", dest="save_attachments", action="store_true",
                        help="Save email attachments alongside PDFs")
    parser.add_argument("--merge", dest="merge_output", action="store_true",
                        help="Merge all emails into a single PDF file")
    parser.add_argument("--max-workers", dest="max_workers", type=int, default=4,
                        help="Parallel PDF generation workers (default: 4)")
    parser.add_argument("--list-mailboxes", dest="list_mailboxes", action="store_true",
                        help="List all available IMAP mailboxes and exit")

    args = parser.parse_args()

    if not args.list_mailboxes:
        if not args.username:
            parser.error(
                "iCloud username is required. Set ICLOUD_USERNAME in .env or use --username."
            )
        if not args.password:
            parser.error(
                "iCloud password is required. Set ICLOUD_PASSWORD in .env or use --password.\n"
                "Use an app-specific password if 2FA is enabled: "
                "appleid.apple.com > Sign-In and Security > App-Specific Passwords"
            )

    return Config(
        username=args.username or "",
        password=args.password or "",
        mailbox=args.mailbox,
        date_from=args.date_from,
        date_to=args.date_to,
        search_term=args.search_term,
        recent_n=args.recent_n,
        output_dir=args.output_dir,
        save_attachments=args.save_attachments,
        list_mailboxes=args.list_mailboxes,
        merge_output=args.merge_output,
        max_workers=args.max_workers,
    )
