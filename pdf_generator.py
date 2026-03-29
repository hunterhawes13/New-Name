"""Convert ParsedEmail objects to PDF files using WeasyPrint."""

from __future__ import annotations

import html as html_lib
import os
from typing import List, Optional

from email_parser import AttachmentInfo, ParsedEmail

try:
    from bs4 import BeautifulSoup
    _BS4_AVAILABLE = True
except ImportError:
    _BS4_AVAILABLE = False

try:
    from weasyprint import HTML as WeasyHTML
    _WEASYPRINT_AVAILABLE = True
except ImportError:
    _WEASYPRINT_AVAILABLE = False


_HTML_TEMPLATE = """\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  body {{
    font-family: Arial, Helvetica, sans-serif;
    font-size: 12px;
    max-width: 800px;
    margin: 0 auto;
    padding: 24px;
    color: #222;
    line-height: 1.5;
  }}
  .email-header {{
    background: #f5f7fa;
    border-left: 4px solid #0071e3;
    padding: 12px 16px;
    margin-bottom: 20px;
    border-radius: 0 4px 4px 0;
  }}
  .email-header table {{
    border-collapse: collapse;
    width: 100%;
  }}
  .email-header td.label {{
    font-weight: bold;
    color: #444;
    white-space: nowrap;
    padding-right: 12px;
    padding-bottom: 4px;
    vertical-align: top;
    width: 70px;
  }}
  .email-header td.value {{
    color: #333;
    padding-bottom: 4px;
    word-break: break-word;
  }}
  .divider {{
    border: none;
    border-top: 1px solid #ddd;
    margin: 16px 0;
  }}
  .email-body {{
    word-wrap: break-word;
    overflow-wrap: break-word;
  }}
  .email-body img {{
    max-width: 100%;
    height: auto;
  }}
  .email-body pre {{
    white-space: pre-wrap;
    word-wrap: break-word;
    font-family: "Courier New", Courier, monospace;
    font-size: 11px;
    background: #f9f9f9;
    padding: 12px;
    border-radius: 4px;
    border: 1px solid #e8e8e8;
  }}
  .attachment-section {{
    margin-top: 24px;
    padding: 12px 16px;
    background: #fff8e1;
    border: 1px solid #f0c040;
    border-radius: 4px;
  }}
  .attachment-section h4 {{
    margin: 0 0 8px 0;
    font-size: 12px;
    color: #666;
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }}
  .attachment-section ul {{
    margin: 0;
    padding-left: 18px;
  }}
  .attachment-section li {{
    color: #555;
    margin-bottom: 2px;
  }}
</style>
</head>
<body>
  <div class="email-header">
    <table>
      <tr>
        <td class="label">From</td>
        <td class="value">{sender}</td>
      </tr>
      <tr>
        <td class="label">To</td>
        <td class="value">{recipients}</td>
      </tr>
      <tr>
        <td class="label">Date</td>
        <td class="value">{date}</td>
      </tr>
      <tr>
        <td class="label">Subject</td>
        <td class="value">{subject}</td>
      </tr>
    </table>
  </div>
  <hr class="divider">
  <div class="email-body">{body}</div>
  {attachment_section}
</body>
</html>
"""


def _sanitize_html(html: str) -> str:
    """Strip scripts and dangerous tags, keep visual content."""
    if not _BS4_AVAILABLE:
        return html
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "noscript", "object", "embed", "applet"]):
        tag.decompose()
    # Remove external stylesheet links (they won't load and slow rendering)
    for tag in soup.find_all("link", rel=lambda v: v and "stylesheet" in v):
        tag.decompose()
    return str(soup)


def _attachment_section_html(attachments: List[AttachmentInfo]) -> str:
    if not attachments:
        return ""
    items = "".join(
        f"<li>{html_lib.escape(a.name)} "
        f"<em>({a.content_type}, {a.size_bytes:,} bytes)</em></li>"
        for a in attachments
    )
    return (
        '<div class="attachment-section">'
        "<h4>Attachments</h4>"
        f"<ul>{items}</ul>"
        "</div>"
    )


def email_to_pdf(parsed: ParsedEmail, output_path: str) -> None:
    """Render a ParsedEmail to a PDF file at output_path."""
    if not _WEASYPRINT_AVAILABLE:
        raise RuntimeError(
            "WeasyPrint is not installed. Run: pip install weasyprint\n"
            "System packages may also be needed — see README.md."
        )

    # Choose body content
    if parsed.html_body:
        body = _sanitize_html(parsed.html_body)
    elif parsed.text_body:
        body = f"<pre>{html_lib.escape(parsed.text_body)}</pre>"
    else:
        body = "<p><em>(No message body)</em></p>"

    # Format date
    try:
        date_str = parsed.date.strftime("%A, %B %-d, %Y at %-I:%M %p %Z").strip()
    except ValueError:
        date_str = parsed.date.strftime("%Y-%m-%d %H:%M %Z").strip()

    html_content = _HTML_TEMPLATE.format(
        sender=html_lib.escape(parsed.sender),
        recipients=html_lib.escape(", ".join(parsed.recipients) or "(none)"),
        date=html_lib.escape(date_str),
        subject=html_lib.escape(parsed.subject),
        body=body,
        attachment_section=_attachment_section_html(parsed.attachments),
    )

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    WeasyHTML(string=html_content).write_pdf(output_path)


def merge_pdfs(pdf_paths: List[str], output_path: str) -> None:
    """Merge multiple PDF files into one using WeasyPrint document concatenation."""
    if not _WEASYPRINT_AVAILABLE:
        raise RuntimeError("WeasyPrint is not installed.")

    try:
        # WeasyPrint >= 53 supports document concatenation natively
        from weasyprint import HTML as WH, Document
        documents = [WH(filename=p).render() for p in pdf_paths]
        all_pages = [page for doc in documents for page in doc.pages]
        documents[0].copy(all_pages).write_pdf(output_path)
    except (ImportError, AttributeError):
        # Fallback: use pypdf if available
        try:
            from pypdf import PdfWriter
            writer = PdfWriter()
            for path in pdf_paths:
                writer.append(path)
            with open(output_path, "wb") as f:
                writer.write(f)
        except ImportError:
            raise RuntimeError(
                "Could not merge PDFs. Install pypdf as a fallback: pip install pypdf"
            )
