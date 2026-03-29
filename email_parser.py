"""Parse raw RFC 2822 email messages into structured Python objects."""

from __future__ import annotations

import base64
import email
import email.header
import email.message
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Dict, List, Optional


@dataclass
class AttachmentInfo:
    name: str
    content_type: str
    size_bytes: int
    payload: Optional[bytes] = None  # only set when save_attachments=True


@dataclass
class ParsedEmail:
    uid: str
    subject: str
    sender: str
    recipients: List[str]
    date: datetime
    html_body: Optional[str]
    text_body: Optional[str]
    attachments: List[AttachmentInfo] = field(default_factory=list)
    inline_images: Dict[str, bytes] = field(default_factory=dict)  # cid -> bytes


def _decode_header_value(raw: Optional[str]) -> str:
    """Decode an RFC 2047 encoded header value to a plain string."""
    if not raw:
        return ""
    parts = email.header.decode_header(raw)
    decoded_parts = []
    for part, charset in parts:
        if isinstance(part, bytes):
            decoded_parts.append(part.decode(charset or "utf-8", errors="replace"))
        else:
            decoded_parts.append(part)
    return "".join(decoded_parts)


def _parse_date(msg: email.message.Message) -> datetime:
    """Extract and parse the Date header, falling back to now."""
    date_str = msg.get("Date")
    if date_str:
        try:
            return parsedate_to_datetime(date_str)
        except Exception:
            pass
    return datetime.now(tz=timezone.utc)


def _rewrite_cid_references(html: str, inline_images: Dict[str, bytes]) -> str:
    """Replace cid: image references with base64 data URIs."""
    for cid, img_bytes in inline_images.items():
        # Detect image type from magic bytes
        mime_type = _detect_image_mime(img_bytes)
        b64 = base64.b64encode(img_bytes).decode("ascii")
        data_uri = f"data:{mime_type};base64,{b64}"
        # Replace both cid:X and cid:<X> variants
        html = html.replace(f"cid:{cid}", data_uri)
        html = html.replace(f"cid:&lt;{cid}&gt;", data_uri)
    return html


def _detect_image_mime(data: bytes) -> str:
    """Detect image MIME type from magic bytes."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/png"  # safe fallback


def parse(uid: str, raw_bytes: bytes, save_attachments: bool = False) -> ParsedEmail:
    """Parse raw email bytes into a ParsedEmail dataclass."""
    msg = email.message_from_bytes(raw_bytes)

    subject = _decode_header_value(msg.get("Subject")) or "(no subject)"
    sender = _decode_header_value(msg.get("From")) or "(unknown sender)"
    to_raw = msg.get("To", "")
    cc_raw = msg.get("Cc", "")
    recipients = [
        r.strip()
        for r in (to_raw + (", " + cc_raw if cc_raw else "")).split(",")
        if r.strip()
    ]
    date = _parse_date(msg)

    html_body: Optional[str] = None
    text_body: Optional[str] = None
    attachments: List[AttachmentInfo] = []
    inline_images: Dict[str, bytes] = {}

    for part in msg.walk():
        content_type = part.get_content_type()
        content_disposition = part.get("Content-Disposition", "")
        content_id = part.get("Content-ID", "").strip("<>")
        filename = part.get_filename()

        # Decode filename if encoded
        if filename:
            filename = _decode_header_value(filename)

        is_attachment = "attachment" in content_disposition or (
            filename and "inline" not in content_disposition
        )

        if content_type == "text/html" and not is_attachment:
            charset = part.get_content_charset() or "utf-8"
            payload = part.get_payload(decode=True)
            if payload:
                html_body = payload.decode(charset, errors="replace")

        elif content_type == "text/plain" and not is_attachment:
            charset = part.get_content_charset() or "utf-8"
            payload = part.get_payload(decode=True)
            if payload:
                text_body = payload.decode(charset, errors="replace")

        elif content_type.startswith("image/") and content_id and not is_attachment:
            # Inline image referenced by CID
            payload = part.get_payload(decode=True)
            if payload:
                inline_images[content_id] = payload

        elif is_attachment and content_type != "multipart/mixed":
            payload = part.get_payload(decode=True) or b""
            attachments.append(AttachmentInfo(
                name=filename or "attachment",
                content_type=content_type,
                size_bytes=len(payload),
                payload=payload if save_attachments else None,
            ))

    # Rewrite inline image CID references to data URIs
    if html_body and inline_images:
        html_body = _rewrite_cid_references(html_body, inline_images)

    return ParsedEmail(
        uid=uid,
        subject=subject,
        sender=sender,
        recipients=recipients,
        date=date,
        html_body=html_body,
        text_body=text_body,
        attachments=attachments,
        inline_images=inline_images,
    )
