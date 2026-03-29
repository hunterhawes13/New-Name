"""IMAP connection and email fetching for iCloud Mail."""

from __future__ import annotations

import imaplib
import ssl
from contextlib import contextmanager
from datetime import datetime
from typing import Generator, List, Optional, Tuple

IMAP_HOST = "imap.mail.me.com"
IMAP_PORT = 993
SOCKET_TIMEOUT = 30  # seconds


@contextmanager
def imap_session(username: str, password: str) -> Generator[imaplib.IMAP4_SSL, None, None]:
    """Open an authenticated iCloud IMAP session."""
    ctx = ssl.create_default_context()
    conn = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT, ssl_context=ctx)
    conn.socket().settimeout(SOCKET_TIMEOUT)
    try:
        conn.login(username, password)
        yield conn
    except imaplib.IMAP4.error as exc:
        msg = str(exc)
        if "AUTHENTICATIONFAILED" in msg or "authentication failed" in msg.lower():
            raise SystemExit(
                "\nAuthentication failed.\n"
                "If your Apple ID has two-factor authentication enabled (the default),\n"
                "you must use an app-specific password instead of your regular password.\n\n"
                "Generate one at:\n"
                "  appleid.apple.com > Sign-In and Security > App-Specific Passwords\n"
            ) from exc
        raise
    finally:
        try:
            conn.logout()
        except Exception:
            pass


def list_mailboxes(conn: imaplib.IMAP4_SSL) -> List[str]:
    """Return all mailbox names available on the account."""
    typ, data = conn.list()
    if typ != "OK":
        return []
    mailboxes = []
    for item in data:
        if isinstance(item, bytes):
            # Format: (\HasNoChildren) "/" "INBOX"
            decoded = item.decode("utf-8", errors="replace")
            # Extract the last quoted or unquoted name
            parts = decoded.rsplit(" ", 1)
            name = parts[-1].strip().strip('"')
            mailboxes.append(name)
    return mailboxes


def _build_search_criteria(
    date_from: Optional[str],
    date_to: Optional[str],
    search_term: Optional[str],
) -> str:
    """Build an IMAP SEARCH criteria string from optional filters."""
    parts = []
    if date_from:
        d = datetime.strptime(date_from, "%Y-%m-%d")
        parts.append(f'SINCE "{d.strftime("%d-%b-%Y")}"')
    if date_to:
        d = datetime.strptime(date_to, "%Y-%m-%d")
        parts.append(f'BEFORE "{d.strftime("%d-%b-%Y")}"')
    if search_term:
        # Escape double quotes in the search term
        safe_term = search_term.replace('"', '\\"')
        parts.append(f'TEXT "{safe_term}"')
    return " ".join(parts) if parts else "ALL"


def fetch_emails(
    conn: imaplib.IMAP4_SSL,
    mailbox: str,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search_term: Optional[str] = None,
    recent_n: Optional[int] = None,
) -> List[Tuple[str, bytes]]:
    """
    Fetch raw email bytes from the specified mailbox.

    Returns a list of (uid, raw_message_bytes) tuples sorted newest-first.
    """
    # Select mailbox
    typ, data = conn.select(f'"{mailbox}"', readonly=True)
    if typ != "OK":
        available = list_mailboxes(conn)
        names = "\n  ".join(available) if available else "(none found)"
        raise SystemExit(
            f'\nMailbox "{mailbox}" not found.\n'
            f"Available mailboxes:\n  {names}\n"
            "Use --mailbox to specify the correct name, or --list-mailboxes to see them all.\n"
        )

    criteria = _build_search_criteria(date_from, date_to, search_term)
    typ, data = conn.uid("search", None, criteria)
    if typ != "OK" or not data or not data[0]:
        return []

    uids = data[0].split()
    # Sort descending (newest first by UID)
    uids = sorted(uids, key=lambda x: int(x), reverse=True)

    if recent_n is not None:
        uids = uids[:recent_n]

    results: List[Tuple[str, bytes]] = []
    for uid in uids:
        typ, msg_data = conn.uid("fetch", uid, "(BODY[] FLAGS)")
        if typ != "OK" or not msg_data or msg_data[0] is None:
            continue
        # msg_data[0] is (header, body) tuple
        raw = msg_data[0]
        if isinstance(raw, tuple) and len(raw) >= 2:
            results.append((uid.decode("ascii"), raw[1]))

    return results
