# UpiSentry — Pre-PIN UPI QR & Quishing Firewall

UpiSentry helps everyday users, small shopkeepers, and payment teams check **UPI QR codes** and **payment links** *before* entering a UPI PIN—in plain language and in under a second.

---

## Why UpiSentry?
UPI settles irreversibly in seconds, leaving almost no window to recover funds after a user enters their PIN. Built-in warnings suffer from banner blindness and cannot read surrounding WhatsApp/SMS lures or detect physically swapped shop stickers.

UpiSentry sits **before** the UPI app handoff (respecting Android/iOS sandboxing and `FLAG_SECURE` constraints):
1. **Context-Aware Intent Contradiction:** Compares what the sender *promised* (*"Scan to receive ₹5,000 refund"*) against what the decoded QR *actually executes* (`upi://pay` outbound debit or `upi://mandate` auto-debit).
2. **Who Pays Whom? Visual Card:** Replaces vague risk scores with a plain-English direction flow (`YOUR BANK ACCOUNT ── ₹X GOES OUT ──▶ Recipient`) and blocks payment handoff on `RED`.
3. **Physical Shop Sticker Tamper Check:** Matches scanned counter QRs against registered shop UPI IDs in SQLite.
4. **UPI-Native & Quishing Forensics:**
   * Multi-pass QR image decoding (**light-mode**, **dark-mode inverted PhonePe QRs**, **WeChat CNN logo QRs**, multi-scale, and tall phone screenshots).
   * EMVCo / BharatQR TLV parsing with **CRC16-CCITT** checksum validation.
   * Dummy/placeholder QR detection (`yourname@bank`, `Your Shop Name`), empty `tel:` / USSD dialer trap detection, invalid VPA format (`missing @`), and unrecognized PSP handle checks.
   * SSRF-safe shortened URL expansion (`bit.ly`, `tinyurl`, etc.) with HTML embedded `upi://` / `intent://` extraction and lookalike Indian bank/utility brand detection (`SBI`, `HDFC`, `ICICI`, `Axis`, `NPCI`, `PhonePe`, `Paytm`, `UIDAI`, `BESCOM`, `MSEDCL`).

---

## Architecture

```text
[Next.js 16 PWA — / , /scan , /console]
          │  Same-origin proxy (/api/*)
          ▼
[FastAPI Risk Engine — Python 3.13]
  ├── Multi-pass QR Image Decoder (OpenCV + WeChatQRCode + Pillow)
  ├── Payload Parser (upi://pay, upi://mandate, intent://, EMVCo/BharatQR, URLs)
  ├── SSRF-Safe Redirect Unshortener + Brand Impersonation Detector
  ├── Context-Aware Intent Contradiction Engine (Rules + scikit-learn TF-IDF)
  ├── UPI Structural & Placeholder Forensics + Shop Tamper Check
  └── SQLite Store (Verified Shops, Community Scam Reports, Scan Audit Log)
```

---

## Local Setup (Zero API Keys Required)

### 1. Backend (`backend/`)
```bash
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```
* Automatically creates `backend/data/upisentry.db` on startup (no external DB server needed).
* Interactive OpenAPI docs: `http://localhost:8000/docs`

### 2. Frontend PWA (`frontend/`)
```bash
cd frontend
npm install
npm run build
npm run start
```
* App: `http://localhost:3000` (proxies `/api/*` to `http://127.0.0.1:8000`, avoiding CORS issues on mobile LAN testing).
* Mobile camera note: Live in-browser video scanning requires `localhost` or `HTTPS`. Over local HTTP Wi-Fi from a phone, **Upload Image** and **Take Photo with Phone Camera** work natively.

---

## Running Tests
```bash
cd backend
python -m unittest discover -s tests -v
```

```bash
cd frontend
npx tsc --noEmit
npm run build
```

---

## Honest Real-World Boundaries
* **No public NPCI UPI ID lookup API exists** for third-party apps; UpiSentry flags scams via protocol/handle forensics, intent contradiction, community scam reports, registered shop matching, and live URL inspection (never fake lookups).
* **Live URL unshortening** requires internet access; when offline, shortened links degrade safely to a `CAUTION` warning without crashing.
* For cybercrime reporting in India, call **1930** or visit `https://cybercrime.gov.in`.
