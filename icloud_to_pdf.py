#!/usr/bin/env python3
"""
icloud_to_pdf.py - Download iCloud emails and save them as PDFs.

Usage: python icloud_to_pdf.py --help
"""

from __future__ import annotations

import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Optional, Tuple

from config import Config, parse_args
from email_parser import ParsedEmail, parse as parse_email
from icloud_client import fetch_emails, imap_session, list_mailboxes
from pdf_generator import email_to_pdf, merge_pdfs


def make_filename(parsed: ParsedEmail) -> str:
    """Generate a safe, descriptive filename for an email PDF."""
    date_str = parsed.date.strftime("%Y-%m-%d")
    # Strip characters that are problematic in filenames
    safe_subject = re.sub(r"[^\w\s\-]", "", parsed.subject).strip()
    safe_subject = re.sub(r"\s+", "_", safe_subject)[:60]
    safe_subject = safe_subject or "no_subject"
    return f"{date_str}_{safe_subject}.pdf"


def process_one(
    uid: str,
    raw_bytes: bytes,
    output_dir: str,
    save_attachments: bool,
) -> Tuple[str, Optional[str]]:
    """
    Parse one raw email and render it to PDF.

    Returns (uid, output_path) on success, or (uid, None) on failure.
    Errors are caught so a single bad email doesn't abort the batch.
    """
    try:
        parsed = parse_email(uid, raw_bytes, save_attachments=save_attachments)
        filename = make_filename(parsed)
        output_path = os.path.join(output_dir, filename)

        # Handle duplicate filenames
        if os.path.exists(output_path):
            base, ext = os.path.splitext(output_path)
            output_path = f"{base}_{uid}{ext}"

        email_to_pdf(parsed, output_path)

        # Save attachments if requested
        if save_attachments and parsed.attachments:
            att_dir = os.path.join(output_dir, "attachments", f"uid_{uid}")
            os.makedirs(att_dir, exist_ok=True)
            for att in parsed.attachments:
                if att.payload:
                    att_path = os.path.join(att_dir, att.name)
                    with open(att_path, "wb") as f:
                        f.write(att.payload)

        return uid, output_path

    except Exception as exc:
        print(f"  [!] Failed UID {uid}: {exc}", file=sys.stderr)
        # Write a stub PDF so the caller knows it was attempted
        try:
            stub_path = os.path.join(output_dir, f"ERROR_uid_{uid}.pdf")
            _write_stub_pdf(uid, str(exc), stub_path)
        except Exception:
            pass
        return uid, None


def _write_stub_pdf(uid: str, error: str, path: str) -> None:
    """Write a minimal error-indicator PDF."""
    try:
        from weasyprint import HTML as WeasyHTML
        html = (
            f"<html><body>"
            f"<h2>Email could not be rendered</h2>"
            f"<p><b>UID:</b> {uid}</p>"
            f"<p><b>Error:</b> {error}</p>"
            f"</body></html>"
        )
        WeasyHTML(string=html).write_pdf(path)
    except Exception:
        pass


def run(config: Config) -> int:
    """Main execution. Returns exit code."""
    # --list-mailboxes mode
    if config.list_mailboxes:
        print("Connecting to iCloud...")
        with imap_session(config.username, config.password) as conn:
            mailboxes = list_mailboxes(conn)
        if mailboxes:
            print(f"\nAvailable mailboxes ({len(mailboxes)}):")
            for name in sorted(mailboxes):
                print(f"  {name}")
        else:
            print("No mailboxes found.")
        return 0

    os.makedirs(config.output_dir, exist_ok=True)

    print(f"Connecting to iCloud ({config.username})...")
    with imap_session(config.username, config.password) as conn:
        print(f"Fetching emails from '{config.mailbox}'...")
        raw_emails = fetch_emails(
            conn,
            mailbox=config.mailbox,
            date_from=config.date_from,
            date_to=config.date_to,
            search_term=config.search_term,
            recent_n=config.recent_n,
        )

    if not raw_emails:
        print("No emails matched your criteria.")
        return 0

    total = len(raw_emails)
    print(f"Found {total} email(s). Converting to PDF...")

    saved_paths: List[str] = []
    failed = 0

    with ThreadPoolExecutor(max_workers=config.max_workers) as pool:
        futures = {
            pool.submit(
                process_one,
                uid,
                raw_bytes,
                config.output_dir,
                config.save_attachments,
            ): uid
            for uid, raw_bytes in raw_emails
        }
        done = 0
        for future in as_completed(futures):
            done += 1
            uid, path = future.result()
            if path:
                saved_paths.append(path)
                print(f"  [{done}/{total}] Saved: {os.path.basename(path)}")
            else:
                failed += 1
                print(f"  [{done}/{total}] Failed: UID {uid}")

    # Merge if requested
    if config.merge_output and saved_paths:
        # Sort by filename (date-prefixed) for chronological order
        saved_paths.sort()
        merge_path = os.path.join(config.output_dir, "all_emails_merged.pdf")
        print(f"\nMerging {len(saved_paths)} PDFs into {merge_path} ...")
        try:
            merge_pdfs(saved_paths, merge_path)
            print(f"Merged PDF saved: {merge_path}")
        except Exception as exc:
            print(f"[!] Merge failed: {exc}", file=sys.stderr)

    print(
        f"\nDone. {len(saved_paths)} PDF(s) saved to: {os.path.abspath(config.output_dir)}"
        + (f"  ({failed} failed)" if failed else "")
    )

    if saved_paths:
        print(
            "\nTo share with Claude:\n"
            "  1. Open claude.ai and go to your project\n"
            "  2. Click 'Knowledge' > 'Add content'\n"
            "  3. Upload the PDF(s) from the output directory\n"
            + (
                f"  Tip: Use the merged file for easiest upload: all_emails_merged.pdf\n"
                if config.merge_output
                else "  Tip: Re-run with --merge to combine all emails into one PDF for easier upload.\n"
            )
        )

    return 0 if failed == 0 else 1


def main() -> None:
    config = parse_args()
    sys.exit(run(config))


if __name__ == "__main__":
    main()
