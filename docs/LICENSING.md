# SpectraFind licensing (v3.16)

SpectraFind is a desktop program that runs **offline**. It needs the internet only to
register (once) and, when available, to check for renewals. Users download it from a Google Drive link,
register with their Gmail address, and get a **30-day free trial**. To renew, they press *Request renewal*
in the app (or email **info@metaspeq.com**), and an admin extends the licence in the Google Sheet. They can also
**pay online through Razorpay** (UPI, card, net banking), which extends the licence automatically.

## How it works

```
 Desktop app  ──HTTPS JSON──▶  Apps Script web app  ──▶  "Licenses" tab in spectrafindCalibrationLoginDatabase
 (public key)  ◀─signed licence─  (private key, runs as info@metaspeq.com, sends the emails)
```

* The app holds **no Google credentials**. The old versions (v3–v3.15) carried a Google service-account
  key that anyone could extract; v3.16 removes it. Revoke that key once v3.16 is out (see the end of this guide).
* On registration the server emails a 6-digit code to the Gmail address. A correct code creates a row
  in the **Licenses** tab with a 30-day trial and returns a licence **signed with RSA-SHA256**.
* The licence file is stored on the computer (`%APPDATA%\SpectraFind\licence.json`). Every
  launch verifies it **offline**: signature, product, computer ID and expiry date. Editing the file,
  copying it to another PC or winding the clock back is detected.
* When online, the app checks in quietly. Renewals, blocks and computer moves made in the sheet take
  effect at that point.
* **One trial per Gmail address and per computer.** A licence is locked to one computer.
* The sheet records the computer's **local and public IP address**, its name and the app version on
  every check-in. The licence is locked to the computer ID, not the IP, because IP addresses change
  whenever a laptop moves between networks. (The public IP is looked up with api.ipify.org.)

## Sheet columns (Licenses tab)

| Column | Meaning |
|---|---|
| Email | Gmail address (key) |
| Name, Organisation | From the registration form |
| Status | `TRIAL`, `ACTIVE` or `BLOCKED` |
| TrialStart | Registration date |
| Expiry | **Last valid day** (YYYY-MM-DD). Edit by hand or with the menu |
| MachineID | Anonymised computer ID (hash). Empty = licence can be activated on a new PC |
| Hostname, LocalIP, PublicIP, AppVersion | Updated on each check-in |
| RegisteredAt, LastCheckIn | Timestamps |
| RenewalRequestedAt | Set when the user presses *Request renewal*; cleared when you extend |
| Notes | Audit trail written by the menu actions |

All columns are plain text so that dates, versions and IDs are not changed by Sheets.

## Admin: the "SpectraFind licences" menu

Select one or more rows in the **Licenses** tab, then:

* **Extend selected by 30 / 90 / 365 days.** Adds to the current expiry if it is still running, otherwise
  starts from today. Sets Status to ACTIVE and clears RenewalRequestedAt.
* **Block / Unblock selected.** A blocked user is stopped at their next online launch.
* **Release computer.** Clears MachineID so the user can activate the same licence on a new PC
  (by registering again with the same Gmail). The old PC is cut off at its next check-in.

Renewal requests arrive at info@metaspeq.com with the user's details; *Reply* goes to the user.

## Online payment (Razorpay)

When a licence has expired, the app shows the active plans from the **Plans** tab with a **Pay online** button:

1. The licence server creates a Razorpay **payment link** for that Gmail address and plan (valid 24 hours) and
   records it in the **Payments** tab as `PENDING`. The app opens the link in the user's browser.
2. The user pays on Razorpay's page. Razorpay emails them its payment receipt.
3. The licence is extended by the plan's days as soon as the server sees the link is paid. It checks when the user
   presses **Check again** (or opens the program while online), and every 10 minutes from a timed trigger.
   The user gets a "licence renewed until …" email; info@metaspeq.com gets a "Payment received" email.

Why polling and not webhooks: Apps Script cannot read HTTP headers, so it cannot verify Razorpay's webhook
signature. Asking Razorpay for the link's status with your API key is just as reliable and cannot be faked.

Safeguards: each payment extends the licence only once; an amount or currency mismatch is marked
`AMOUNT_MISMATCH` and emailed to you instead of being applied; an unpaid link is reused rather than duplicated;
blocked licences cannot pay; expired or cancelled links are marked as such.

**Plans tab** (you edit it, no new build needed):

| PlanID | Name | Days | AmountINR | Active | Description |
|---|---|---|---|---|---|
| Q | 3 months | 90 | *your price* | TRUE | shown next to the price |
| Y | 1 year | 365 | *your price* | TRUE | |

`AmountINR` is what the customer pays, so include GST if you charge it. Plans with Active ≠ TRUE or no price are
hidden. If the Razorpay keys are not set, the app shows email renewal only.

**Payments tab:** PaymentLinkID, Email, MachineID, PlanID, PlanName, Days, AmountINR, Status (`PENDING`, `PAID`,
`EXPIRED`, `CANCELLED`, `AMOUNT_MISMATCH`), ShortURL, CreatedAt, PaidAt, RazorpayPaymentID, Notes.

GST invoices are not generated automatically: the receipt email asks customers to reply for one. Razorpay's own
Invoices feature can be added later.

## Academic licences (from 3.18)

* **Who:** addresses at academic domains (`.ac.in`, `.edu`, `.edu.in`, `.res.in` and others in `CONFIG.ACADEMIC_DOMAIN_SUFFIXES`)
  may register (as well as Gmail). Add institutions without such a domain in the Script property `ACADEMIC_DOMAINS`,
  comma-separated: `ethz.ch, .uni-heidelberg.de` (a leading dot also matches subdomains). No app update is needed.
* **Free project licence:** in the app, the user gives institution, supervisor, project title and 1, 3 or 6 months.
  The server extends the licence at once (at most 183 days per project), marks the row `Tier = ACADEMIC`, logs the
  request in the **Academic** tab and e-mails the user and you. The next project licence can be requested only in the
  last 30 days of the current one. To withdraw one, block the row.
* **Academic plan:** a row in the Plans tab with `Audience` = `academic` is shown and sold only to academic addresses,
  for example `AY  1 year  365  1999  TRUE  Academic: teaching and non-commercial research  academic`.
  Paying an academic plan sets the tier to academic; paying a standard plan sets it to standard.
* **Marking:** the signed licence carries `tier: academic`. Reports then say "Academic licence - not for commercial
  use" on every page and on the cover, and saved models record `licence_tier`. Menu items *Mark selected as academic*
  and *Mark selected as standard* change the tier by hand.
* Existing sheets get the new `Tier` (Licenses) and `Audience` (Plans) columns added automatically on first use.

## One-time setup

1. **Make the key pair** (on any computer with Python and `cryptography`), from the project root:

   ```bash
   python tools/make_license_keys.py
   ```

   This writes `license_public_key.pem` (commit it) and `~/spectrafind-license-private-key.txt`.

2. **Create the Apps Script project.** Open the *spectrafindCalibrationLoginDatabase* sheet signed in as
   **info@metaspeq.com** → *Extensions → Apps Script*.
   * Replace `Code.gs` with `license_server/Code.gs`.
   * *Project Settings*: tick *Show "appsscript.json"*, then replace it with `license_server/appsscript.json`.
   * *Project Settings → Script properties → Add*: name `LICENSE_PRIVATE_KEY`, value = the single line
     from the private key file. Then store that file in a password manager and delete it from the disk.
   * Run `setupAll` once and approve the permissions. That creates the **Licenses**, **Plans** and
     **Payments** tabs. Reload the sheet to see the *SpectraFind licences* menu.

3. **Deploy as a web app.** *Deploy → New deployment → Web app*, Execute as **Me**, Who has access
   **Anyone**. Copy the URL ending in `/exec`.

4. **Razorpay** (optional; skip to offer email renewal only).
   * In the Razorpay Dashboard → *Account & Settings → API Keys*, generate a key. Start with **Test mode** keys
     (`rzp_test_…`) and pay with Razorpay's test UPI/cards; switch to Live keys when it works.
   * Apps Script → *Project Settings → Script properties*: add `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`. Type
     them in yourself; never put them in the app, the repository or an email.
   * Fill in prices in the **Plans** tab and set Active to TRUE.
   * Sheet menu → *SpectraFind licences → Turn on 10-minute payment check*.

5. **Put the URL in the app.** In `config/license_config.py`, set `DEFAULT_LICENSE_SERVER_URL` to that URL.

6. **Build** on Windows with `build_windows.bat`, then upload the `.exe` to Google Drive and share it with
   *Anyone with the link*.

When you change `Code.gs` later, use *Deploy → Manage deployments → Edit → New version*: the URL stays the same.

## Retiring the old login system

Versions up to v3.15 used a different, server-side login method. Once users have moved to v3.16, the
credentials used by those versions are revoked by the owner; old builds stop logging in at that point.

## Testing

```bash
python -m unittest tests.test_license_flow -v
```

Runs the real `Code.gs` in Node against a fake sheet and drives the real Python client through:
trial registration, wrong codes and rate limits, offline launch, copied and edited licence files,
clock rollback, one trial per computer, expiry → renewal request → extension, block/unblock, moving
a licence to a new computer, and Razorpay payment (paid, reused link, applied once, underpayment,
paid while the app is closed, expired link, blocked licence, payments switched off) against a fake Razorpay API. Needs `node` and the `cryptography` package; no Google account is used.
