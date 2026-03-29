# iCloud Emails to PDF

Download emails from iCloud Mail via IMAP and save each one as a PDF — ready to upload to a Claude project.

---

## Requirements

- Python 3.9+
- System libraries for WeasyPrint (handles the PDF rendering):

**macOS**
```bash
brew install weasyprint
```

**Ubuntu / Debian**
```bash
sudo apt install python3-dev libcairo2 libpango-1.0-0 libpangocairo-1.0-0 \
                 libgdk-pixbuf2.0-0 libffi-dev
```

---

## Setup

```bash
# 1. Clone / enter the repo
cd New-Name

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install Python dependencies
pip install -r requirements.txt

# 4. Configure credentials
cp .env.example .env
# Edit .env — fill in your Apple ID and app-specific password (see below)
```

### iCloud App-Specific Password (required for 2FA accounts)

Apple requires an app-specific password when two-factor authentication is enabled (the default for all modern accounts). Your regular Apple ID password will not work.

1. Go to [appleid.apple.com](https://appleid.apple.com)
2. Sign in and navigate to **Sign-In and Security > App-Specific Passwords**
3. Click **+**, name it `email-exporter`, click **Create**
4. Copy the generated `xxxx-xxxx-xxxx-xxxx` password into `.env` as `ICLOUD_PASSWORD`

This password can be revoked at any time without affecting your main Apple ID password.

---

## Usage

```bash
# List all available mailboxes
python icloud_to_pdf.py --list-mailboxes

# Fetch 10 most recent emails from INBOX
python icloud_to_pdf.py --recent 10

# Fetch emails in a date range from a specific folder
python icloud_to_pdf.py --mailbox "Receipts" --date-from 2025-01-01 --date-to 2025-03-31

# Search by keyword
python icloud_to_pdf.py --search "invoice"

# Search and also save attachments to disk
python icloud_to_pdf.py --search "contract" --save-attachments

# Merge all results into a single PDF (easiest to upload to Claude)
python icloud_to_pdf.py --recent 20 --merge

# Custom output directory
python icloud_to_pdf.py --recent 10 --output-dir ~/Desktop/emails-for-claude

# All options
python icloud_to_pdf.py --help
```

PDFs are saved to `./output/` by default, named `YYYY-MM-DD_subject.pdf`.

---

## Sharing with a Claude Project

1. Run the script to generate PDFs in `./output/`
2. Open [claude.ai](https://claude.ai) and navigate to your project
3. Click **Knowledge > Add content** and upload the PDFs
4. Claude reads PDF text natively — you can now ask questions like:
   - *"Summarize all invoices from Q1 2025"*
   - *"Find any emails mentioning contract renewal"*
   - *"What action items appear across these emails?"*

**Tip:** Use `--merge` to combine all emails into a single PDF. This makes bulk uploads faster and lets Claude see all the emails in one context.

---

## Options Reference

| Flag | Description |
|---|---|
| `--username` / `-u` | Apple ID email (or `ICLOUD_USERNAME` env var) |
| `--password` / `-p` | App-specific password (or `ICLOUD_PASSWORD` env var) |
| `--mailbox` / `-m` | Mailbox name (default: `INBOX`) |
| `--date-from` | Fetch emails on/after `YYYY-MM-DD` |
| `--date-to` | Fetch emails before `YYYY-MM-DD` |
| `--search` | Filter emails containing this text |
| `--recent N` | Fetch N most recent emails |
| `--output-dir` | Where to save PDFs (default: `./output`) |
| `--save-attachments` | Also save email attachments to disk |
| `--merge` | Merge all PDFs into `all_emails_merged.pdf` |
| `--max-workers` | Parallel PDF workers (default: 4) |
| `--list-mailboxes` | Print all mailbox names and exit |

---

## Troubleshooting

**Authentication failed**
- Make sure you're using an app-specific password, not your regular Apple ID password.
- Verify `ICLOUD_USERNAME` is your full Apple ID email (e.g. `name@icloud.com` or `name@me.com`).

**Mailbox not found**
- Run `--list-mailboxes` to see the exact mailbox names on your account.
- Some folders use localized names (e.g. `Sent Messages` vs `Sent`).

**WeasyPrint install errors**
- macOS: `brew install weasyprint` installs all system deps automatically.
- Linux: install the `libpango` and `libcairo` packages listed above before `pip install weasyprint`.

**Empty PDFs / missing images**
- Inline images from some senders may be blocked or missing in the raw IMAP message; this is expected behaviour for certain marketing emails.
