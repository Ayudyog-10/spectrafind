/**
 * SpectraFind - licence server (Google Apps Script).
 *
 * Bound to the "spectrafindCalibrationLoginDatabase" Google Sheet and deployed as a web app
 * (Execute as: Me = info@metaspeq.com, Who has access: Anyone). The desktop app holds no Google
 * credentials: it only POSTs JSON to this web app's URL.
 *
 * Flow
 *   1. request_code  {email}                       -> emails a 6-digit code to the Gmail address
 *   2. verify_code   {email, code, machine_id, ...} -> creates/links the licence row, returns a signed licence
 *   3. checkin       {email, machine_id, ...}       -> returns a fresh signed licence (picks up renewals / blocks)
 *   4. request_renewal {email, machine_id, message}  -> stamps the row and notifies ADMIN_EMAIL
 *   5. list_plans      {}                            -> active renewal plans from the Plans tab
 *   6. create_payment  {email, machine_id, plan_id}  -> Razorpay payment link (opened in the user's browser)
 *   7. request_academic {email, machine_id, institution, supervisor, project, days}
 *                                                   -> free academic project licence (academic e-mail only)
 *
 * Academic use: addresses at academic domains (CONFIG.ACADEMIC_DOMAIN_SUFFIXES, plus any listed in the Script
 * property ACADEMIC_DOMAINS, comma-separated, e.g. "ethz.ch,.uni-heidelberg.de") may register, get a free
 * licence per research project (up to ACADEMIC_PROJECT_MAX_DAYS, renewable for the next project near the end),
 * and buy plans whose Audience is "academic". Academic licences carry tier "academic" in the signed licence:
 * the app marks reports "Academic licence - not for commercial use".
 *
 * Online payment (Razorpay): Apps Script cannot read HTTP headers, so Razorpay webhooks cannot be verified
 * here. Instead the server asks Razorpay for the link's status: on every checkin from that user and every
 * 10 minutes from a timed trigger (sweepPendingPayments). A paid link extends the licence exactly once.
 * Keys live in Script properties RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET (use rzp_test_ keys to try it out).
 *
 * The licence is a JSON payload signed with RSA-SHA256 (PKCS#1 v1.5). The private key lives only in this
 * script's Script Properties (LICENSE_PRIVATE_KEY); the app ships the matching public key and verifies
 * the licence offline on every launch.
 *
 * Admin: the sheet gets a "SpectraFind licences" menu to extend, block or move a licence.
 */

var CONFIG = {
  SHEET_NAME: 'Licenses',
  ADMIN_EMAIL: 'info@metaspeq.com',
  TRIAL_DAYS: 30,
  CODE_TTL_SECONDS: 600,        // a code is valid for 10 minutes
  MAX_CODE_ATTEMPTS: 5,         // wrong guesses before the code is discarded
  CODE_COOLDOWN_SECONDS: 60,    // one code email per address per minute
  MAX_CODES_PER_DAY: 10,        // per address
  ALLOWED_EMAIL_DOMAINS: ['gmail.com', 'googlemail.com'],  // empty array = any address
  PRODUCT: 'SpectraFind',
  PLANS_SHEET: 'Plans',
  PAYMENTS_SHEET: 'Payments',
  CURRENCY: 'INR',
  PAYMENT_LINK_HOURS: 24,        // an unpaid link expires after a day
  RAZORPAY_API: 'https://api.razorpay.com/v1',
  ACADEMIC_DOMAIN_SUFFIXES: ['.ac.in', '.edu', '.edu.in', '.res.in', '.ernet.in', '.ac.uk', '.edu.au', '.ac.nz',
                             '.ac.jp', '.edu.sg', '.ac.za', '.edu.cn', '.ac.cn', '.ac.kr', '.ac.id', '.edu.my',
                             '.ac.bd', '.edu.pk', '.ac.lk', '.edu.np', '.ac.th', '.ac.il', '.ac.at', '.edu.br'],
  ACADEMIC_SHEET: 'Academic',
  ACADEMIC_PROJECT_MAX_DAYS: 183,   // one free project licence: up to about 6 months
  ACADEMIC_PROJECT_MIN_DAYS: 30,
  ACADEMIC_RENEW_WINDOW_DAYS: 30    // the next project licence can be requested in the last 30 days
};

var COLUMNS = [
  'Email', 'Name', 'Organisation', 'Status', 'TrialStart', 'Expiry',
  'MachineID', 'Hostname', 'LocalIP', 'PublicIP', 'AppVersion',
  'RegisteredAt', 'LastCheckIn', 'RenewalRequestedAt', 'Notes', 'Tier'
];

// Audience: empty or "all" = everyone; "academic" = only academic e-mail addresses.
var PLAN_COLUMNS = ['PlanID', 'Name', 'Days', 'AmountINR', 'Active', 'Description', 'Audience'];

var ACADEMIC_COLUMNS = ['RequestedAt', 'Email', 'Institution', 'Supervisor', 'Project', 'Days', 'GrantedUntil', 'MachineID'];

// Columns added after the first release: added to an existing sheet's header automatically when missing.
var LATER_COLUMNS = ['Tier', 'Audience'];
var TIER = { ACADEMIC: 'ACADEMIC', STANDARD: '' };

var PAYMENT_COLUMNS = [
  'PaymentLinkID', 'Email', 'MachineID', 'PlanID', 'PlanName', 'Days', 'AmountINR', 'Status',
  'ShortURL', 'CreatedAt', 'PaidAt', 'RazorpayPaymentID', 'Notes'
];

var STATUS = { TRIAL: 'TRIAL', ACTIVE: 'ACTIVE', BLOCKED: 'BLOCKED' };
var PAY = { PENDING: 'PENDING', PAID: 'PAID', EXPIRED: 'EXPIRED', CANCELLED: 'CANCELLED', MISMATCH: 'AMOUNT_MISMATCH' };

// ───────────────────────────── web app entry point ─────────────────────────────

function doPost(e) {
  var req;
  try {
    req = JSON.parse(e && e.postData && e.postData.contents ? e.postData.contents : '{}');
  } catch (err) {
    return reply_({ ok: false, error: 'bad_request', message: 'Request was not valid JSON.' });
  }
  var lock = LockService.getScriptLock();
  try {
    lock.waitLock(20000);
  } catch (err) {
    return reply_({ ok: false, error: 'busy', message: 'The licence server is busy. Please try again.' });
  }
  try {
    return reply_(route_(req));
  } catch (err) {
    console.error(err && err.stack ? err.stack : err);
    return reply_({ ok: false, error: 'server_error', message: 'Licence server error. Please try again later.' });
  } finally {
    lock.releaseLock();
  }
}

function doGet() {
  return reply_({ ok: true, service: CONFIG.PRODUCT + ' licence server' });
}

function route_(req) {
  switch (req.action) {
    case 'request_code': return requestCode_(req);
    case 'verify_code': return verifyCode_(req);
    case 'checkin': return checkin_(req);
    case 'request_renewal': return requestRenewal_(req);
    case 'list_plans': return listPlans_(req);
    case 'request_academic': return requestAcademic_(req);
    case 'create_payment': return createPayment_(req);
    default: return { ok: false, error: 'unknown_action', message: 'Unknown action.' };
  }
}

function reply_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

// ───────────────────────────── actions ─────────────────────────────

function requestCode_(req) {
  var email = normEmail_(req.email);
  var bad = checkEmail_(email);
  if (bad) return bad;

  var cache = CacheService.getScriptCache();
  if (cache.get('cooldown:' + email)) {
    return { ok: false, error: 'too_soon', message: 'A code was sent less than a minute ago. Please check your inbox.' };
  }
  var dayKey = 'count:' + email + ':' + today_();
  var sent = Number(cache.get(dayKey) || 0);
  if (sent >= CONFIG.MAX_CODES_PER_DAY) {
    return { ok: false, error: 'too_many', message: 'Too many codes requested today. Please try again tomorrow.' };
  }

  var code = String(Math.floor(100000 + Math.random() * 900000));
  cache.put('code:' + email, JSON.stringify({ h: sha256Hex_(email + ':' + code), tries: 0 }), CONFIG.CODE_TTL_SECONDS);
  cache.put('cooldown:' + email, '1', CONFIG.CODE_COOLDOWN_SECONDS);
  cache.put(dayKey, String(sent + 1), 86400);

  MailApp.sendEmail({
    to: email,
    subject: CONFIG.PRODUCT + ' verification code: ' + code,
    body: 'Your ' + CONFIG.PRODUCT + ' verification code is ' + code + '.\n\n' +
          'It expires in 10 minutes. If you did not request it, you can ignore this email.\n\n' +
          'METASPEQ - ' + CONFIG.ADMIN_EMAIL,
    name: 'SpectraFind (Ayudyog Private Limited)'
  });
  return { ok: true, message: 'A 6-digit code was sent to ' + email + '.' };
}

function verifyCode_(req) {
  var email = normEmail_(req.email);
  var bad = checkEmail_(email) || checkMachine_(req.machine_id);
  if (bad) return bad;

  var cache = CacheService.getScriptCache();
  var raw = cache.get('code:' + email);
  if (!raw) return { ok: false, error: 'code_expired', message: 'The code has expired. Please request a new one.' };
  var entry = JSON.parse(raw);
  if (entry.h !== sha256Hex_(email + ':' + String(req.code || '').trim())) {
    entry.tries += 1;
    if (entry.tries >= CONFIG.MAX_CODE_ATTEMPTS) {
      cache.remove('code:' + email);
      return { ok: false, error: 'code_locked', message: 'Too many wrong codes. Please request a new one.' };
    }
    cache.put('code:' + email, JSON.stringify(entry), CONFIG.CODE_TTL_SECONDS);
    return { ok: false, error: 'code_wrong', message: 'That code is not correct.' };
  }
  cache.remove('code:' + email);

  var sheet = sheet_();
  var row = findRow_(sheet, 'Email', email);
  var now = new Date();

  if (!row) {
    // New registration: one free trial per Gmail address and per computer.
    if (findRow_(sheet, 'MachineID', req.machine_id)) {
      return { ok: false, error: 'machine_used',
               message: 'This computer has already used its free trial. Please email ' + CONFIG.ADMIN_EMAIL + ' for a licence.' };
    }
    var rec = {
      Email: email, Name: clip_(req.name), Organisation: clip_(req.organisation), Status: STATUS.TRIAL,
      TrialStart: dateStr_(now), Expiry: dateStr_(addDays_(now, CONFIG.TRIAL_DAYS - 1)),  // inclusive: day 1..30
      MachineID: req.machine_id, Hostname: clip_(req.hostname), LocalIP: clip_(req.local_ip),
      PublicIP: clip_(req.public_ip), AppVersion: clip_(req.app_version),
      RegisteredAt: isoStr_(now), LastCheckIn: isoStr_(now), RenewalRequestedAt: '', Notes: '',
      Tier: isAcademic_(email) ? TIER.ACADEMIC : TIER.STANDARD
    };
    sheet.appendRow(COLUMNS.map(function (c) { return rec[c]; }));
    return licenceReply_(rec, 'Your ' + CONFIG.TRIAL_DAYS + '-day free trial has started.');
  }

  var rec2 = readRow_(sheet, row);
  if (rec2.MachineID && rec2.MachineID !== req.machine_id) {
    return { ok: false, error: 'other_machine',
             message: 'This licence is registered to another computer. To move it, email ' + CONFIG.ADMIN_EMAIL + '.' };
  }
  // Same computer re-activating (e.g. reinstall), or an admin released the machine for a move.
  writeCells_(sheet, row, {
    MachineID: req.machine_id, Hostname: clip_(req.hostname), LocalIP: clip_(req.local_ip),
    PublicIP: clip_(req.public_ip), AppVersion: clip_(req.app_version), LastCheckIn: isoStr_(now)
  });
  return licenceReply_(readRow_(sheet, row), 'Licence activated on this computer.');
}

function checkin_(req) {
  var email = normEmail_(req.email);
  var bad = checkEmail_(email) || checkMachine_(req.machine_id);
  if (bad) return bad;
  var sheet = sheet_();
  var row = findRow_(sheet, 'Email', email);
  if (!row) return { ok: false, error: 'not_registered', message: 'No licence found for ' + email + '. Please register again.' };
  var rec = readRow_(sheet, row);
  if (rec.MachineID !== req.machine_id) {
    return { ok: false, error: 'other_machine',
             message: 'This licence is registered to another computer. To move it, email ' + CONFIG.ADMIN_EMAIL + '.' };
  }
  var applied = applyPaidPayments_(email);
  writeCells_(sheet, row, {
    Hostname: clip_(req.hostname), LocalIP: clip_(req.local_ip), PublicIP: clip_(req.public_ip),
    AppVersion: clip_(req.app_version), LastCheckIn: isoStr_(new Date())
  });
  return licenceReply_(readRow_(sheet, row), applied ? 'Thank you, your payment was received and your licence was extended.' : '');
}

function requestRenewal_(req) {
  var email = normEmail_(req.email);
  var bad = checkEmail_(email) || checkMachine_(req.machine_id);
  if (bad) return bad;
  var sheet = sheet_();
  var row = findRow_(sheet, 'Email', email);
  if (!row) return { ok: false, error: 'not_registered', message: 'No licence found for ' + email + '.' };
  var rec = readRow_(sheet, row);
  if (rec.MachineID !== req.machine_id) return { ok: false, error: 'other_machine', message: 'Licence belongs to another computer.' };

  var cache = CacheService.getScriptCache();
  if (!cache.get('renew:' + email)) {
    cache.put('renew:' + email, '1', 3600);  // at most one notification per hour per licence
    writeCells_(sheet, row, { RenewalRequestedAt: isoStr_(new Date()) });
    MailApp.sendEmail({
      to: CONFIG.ADMIN_EMAIL,
      replyTo: email,
      subject: 'Renewal request: ' + CONFIG.PRODUCT + ' - ' + email,
      body: 'Renewal requested for ' + CONFIG.PRODUCT + '.\n\n' +
            'Email: ' + email + '\nName: ' + rec.Name + '\nOrganisation: ' + rec.Organisation +
            '\nStatus: ' + rec.Status + '\nExpiry: ' + rec.Expiry + '\nMachine: ' + rec.MachineID +
            '\nHostname: ' + rec.Hostname + '\nPublic IP: ' + rec.PublicIP +
            '\n\nMessage from user:\n' + clip_(req.message, 1000) +
            '\n\nTo renew: open the sheet, select the row, SpectraFind licences > Extend.\n' +
            SpreadsheetApp.getActive().getUrl()
    });
  }
  return { ok: true, message: 'Your renewal request was sent to ' + CONFIG.ADMIN_EMAIL + '. We will reply by email.' };
}

function requestAcademic_(req) {
  var email = normEmail_(req.email);
  var bad = checkEmail_(email) || checkMachine_(req.machine_id);
  if (bad) return bad;
  if (!isAcademic_(email)) {
    return { ok: false, error: 'not_academic',
             message: 'Free academic licences are for university and research-institute e-mail addresses. ' +
                      'If your institution is not recognised, email ' + CONFIG.ADMIN_EMAIL + '.' };
  }
  var sheet = sheet_();
  var row = findRow_(sheet, 'Email', email);
  if (!row) return { ok: false, error: 'not_registered', message: 'No licence found for ' + email + '. Please register first.' };
  var rec = readRow_(sheet, row);
  if (rec.MachineID !== req.machine_id) return { ok: false, error: 'other_machine', message: 'Licence belongs to another computer.' };
  if (rec.Status === STATUS.BLOCKED) return { ok: false, error: 'blocked', message: 'This licence is suspended. Please contact ' + CONFIG.ADMIN_EMAIL + '.' };

  var institution = clip_(req.institution, 150), supervisor = clip_(req.supervisor, 100), project = clip_(req.project, 200);
  if (institution.trim().length < 2 || supervisor.trim().length < 2 || project.trim().length < 5) {
    return { ok: false, error: 'bad_request', message: 'Please give your institution, your supervisor or head of group, and the project title.' };
  }
  var days = Math.round(Number(req.days) || CONFIG.ACADEMIC_PROJECT_MAX_DAYS);
  days = Math.max(CONFIG.ACADEMIC_PROJECT_MIN_DAYS, Math.min(CONFIG.ACADEMIC_PROJECT_MAX_DAYS, days));

  var today = new Date(today_() + 'T00:00:00');
  var expiry = rec.Expiry ? new Date(rec.Expiry + 'T00:00:00') : today;
  var left = Math.round((expiry - today) / 86400000) + 1;
  if (left > CONFIG.ACADEMIC_RENEW_WINDOW_DAYS) {
    var from = dateStr_(addDays_(expiry, -(CONFIG.ACADEMIC_RENEW_WINDOW_DAYS - 1)));
    return { ok: false, error: 'too_early',
             message: 'Your licence runs until ' + rec.Expiry + '. You can apply for the next project licence from ' + from + '.' };
  }

  var newExpiry = extendLicence_(sheet, row, rec, days, 'Academic project licence ' + days + 'd (' + today_() + '): ' + project);
  writeCells_(sheet, row, { Tier: TIER.ACADEMIC });
  var log = academicSheet_();
  var entry = { RequestedAt: isoStr_(new Date()), Email: email, Institution: institution, Supervisor: supervisor,
                Project: project, Days: String(days), GrantedUntil: newExpiry, MachineID: req.machine_id };
  log.appendRow(ACADEMIC_COLUMNS.map(function (c) { return entry[c]; }));

  MailApp.sendEmail({
    to: email,
    subject: CONFIG.PRODUCT + ' academic licence until ' + newExpiry,
    body: 'Your free ' + CONFIG.PRODUCT + ' academic licence for the project "' + project + '" (' + institution +
          ') is valid until ' + newExpiry + '.\n\nAcademic licences are for teaching and non-commercial research only; ' +
          'reports are marked "Academic licence - not for commercial use". For the next project, apply again in the app ' +
          'during the last ' + CONFIG.ACADEMIC_RENEW_WINDOW_DAYS + ' days.\n\nMETASPEQ - ' + CONFIG.ADMIN_EMAIL,
    replyTo: CONFIG.ADMIN_EMAIL,
    name: 'SpectraFind (Ayudyog Private Limited)'
  });
  notifyAdmin_('Academic licence granted: ' + email,
               email + ' (' + institution + ', supervisor ' + supervisor + ')\nProject: ' + project +
               '\nLicence until ' + newExpiry + ' (' + days + ' days, free). Block the row in the sheet to withdraw it.');
  return licenceReply_(readRow_(sheet, row), 'Your free academic licence for this project runs until ' + newExpiry + '.');
}

// ───────────────────────────── licence signing ─────────────────────────────

function licenceReply_(rec, message) {
  var payload = {
    product: CONFIG.PRODUCT,
    email: rec.Email,
    name: rec.Name,
    machine_id: rec.MachineID,
    status: rec.Status,
    expiry: rec.Expiry,             // YYYY-MM-DD, last valid day
    tier: String(rec.Tier || '').toUpperCase() === TIER.ACADEMIC ? 'academic' : 'standard',
    issued_at: isoStr_(new Date())
  };
  var payloadB64 = Utilities.base64EncodeWebSafe(JSON.stringify(payload), Utilities.Charset.UTF_8);
  var sig = Utilities.computeRsaSha256Signature(payloadB64, privateKeyPem_());
  return {
    ok: true,
    message: message,
    academic_eligible: isAcademic_(rec.Email),
    licence: { payload: payloadB64, signature: Utilities.base64EncodeWebSafe(sig) }
  };
}

/** LICENSE_PRIVATE_KEY holds the PKCS#8 key as one line of base64 (the property box is single-line). */
function privateKeyPem_() {
  var raw = PropertiesService.getScriptProperties().getProperty('LICENSE_PRIVATE_KEY');
  if (!raw) throw new Error('LICENSE_PRIVATE_KEY script property is not set');
  if (raw.indexOf('BEGIN PRIVATE KEY') >= 0 && raw.indexOf('\n') >= 0) return raw;
  var b64 = raw.replace(/-----(BEGIN|END) PRIVATE KEY-----/g, '').replace(/\s+/g, '');
  return '-----BEGIN PRIVATE KEY-----\n' + b64.match(/.{1,64}/g).join('\n') + '\n-----END PRIVATE KEY-----\n';
}

// ───────────────────────────── admin menu ─────────────────────────────

function onOpen() {
  SpreadsheetApp.getUi().createMenu('SpectraFind licences')
    .addItem('Extend selected by 30 days', 'extend30')
    .addItem('Extend selected by 90 days', 'extend90')
    .addItem('Extend selected by 365 days', 'extend365')
    .addSeparator()
    .addItem('Block selected', 'blockSelected')
    .addItem('Unblock selected', 'unblockSelected')
    .addItem('Release computer (allow move to a new PC)', 'releaseMachine')
    .addItem('Mark selected as academic (non-commercial)', 'markAcademic')
    .addItem('Mark selected as standard (commercial)', 'markStandard')
    .addSeparator()
    .addItem('Check pending Razorpay payments now', 'sweepPendingPayments')
    .addSeparator()
    .addItem('Set up Licenses, Plans, Payments and Academic tabs', 'setupAll')
    .addItem('Turn on 10-minute payment check', 'installPaymentTrigger')
    .addToUi();
}

function extend30() { extendSelected_(30); }
function extend90() { extendSelected_(90); }
function extend365() { extendSelected_(365); }

function extendSelected_(days) {
  forSelectedRows_(function (sheet, row, rec) {
    extendLicence_(sheet, row, rec, days, 'Extended ' + days + 'd on ' + today_());
  });
}

/** Expiry is the last valid day (inclusive). Still running: add days after it. Lapsed: N days from today. */
function extendLicence_(sheet, row, rec, days, note) {
  var today = new Date(today_() + 'T00:00:00');
  var current = rec.Expiry ? new Date(rec.Expiry + 'T00:00:00') : today;
  var newExpiry = current >= today ? addDays_(current, days) : addDays_(today, days - 1);
  writeCells_(sheet, row, {
    Expiry: dateStr_(newExpiry),
    Status: rec.Status === STATUS.BLOCKED ? STATUS.BLOCKED : STATUS.ACTIVE,
    RenewalRequestedAt: '',
    Notes: appendNote_(rec.Notes, note)
  });
  return dateStr_(newExpiry);
}

function blockSelected() {
  forSelectedRows_(function (sheet, row, rec) {
    writeCells_(sheet, row, { Status: STATUS.BLOCKED, Notes: appendNote_(rec.Notes, 'Blocked ' + today_()) });
  });
}

function unblockSelected() {
  forSelectedRows_(function (sheet, row, rec) {
    writeCells_(sheet, row, { Status: STATUS.ACTIVE, Notes: appendNote_(rec.Notes, 'Unblocked ' + today_()) });
  });
}

function markAcademic() {
  forSelectedRows_(function (sheet, row, rec) {
    writeCells_(sheet, row, { Tier: TIER.ACADEMIC, Notes: appendNote_(rec.Notes, 'Marked academic ' + today_()) });
  });
}

function markStandard() {
  forSelectedRows_(function (sheet, row, rec) {
    writeCells_(sheet, row, { Tier: TIER.STANDARD, Notes: appendNote_(rec.Notes, 'Marked standard ' + today_()) });
  });
}

function releaseMachine() {
  forSelectedRows_(function (sheet, row, rec) {
    writeCells_(sheet, row, {
      MachineID: '', Notes: appendNote_(rec.Notes, 'Released from ' + rec.MachineID + ' on ' + today_())
    });
  });
}

function forSelectedRows_(fn) {
  var sheet = SpreadsheetApp.getActiveSheet();
  if (sheet.getName() !== CONFIG.SHEET_NAME) {
    SpreadsheetApp.getUi().alert('Select rows on the "' + CONFIG.SHEET_NAME + '" tab first.');
    return;
  }
  var range = sheet.getActiveRange();
  var n = 0;
  for (var r = range.getRow(); r < range.getRow() + range.getNumRows(); r++) {
    if (r < 2) continue;
    var rec = readRow_(sheet, r);
    if (!rec.Email) continue;
    fn(sheet, r, rec);
    n++;
  }
  SpreadsheetApp.getActive().toast(n + ' licence(s) updated.');
}

/** Creates the Licenses tab with headers. Safe to run again; existing data is untouched. */
function setupLicenseSheet() {
  var ss = SpreadsheetApp.getActive();
  var sheet = ss.getSheetByName(CONFIG.SHEET_NAME) || ss.insertSheet(CONFIG.SHEET_NAME);
  if (sheet.getLastRow() === 0) {
    sheet.appendRow(COLUMNS);
    sheet.setFrozenRows(1);
    sheet.getRange(1, 1, 1, COLUMNS.length).setFontWeight('bold');
    // Every column is plain text so values round-trip exactly: Sheets would otherwise turn dates into
    // Date objects, version "3.10" into the number 3.1, and an all-digit computer ID into a rounded number.
    sheet.getRange('A:P').setNumberFormat('@');
  }
  return sheet;
}

// ───────────────────────────── online payment (Razorpay) ─────────────────────────────

function paymentsEnabled_() {
  var p = PropertiesService.getScriptProperties();
  return !!(p.getProperty('RAZORPAY_KEY_ID') && p.getProperty('RAZORPAY_KEY_SECRET'));
}

/** Active plans this address may buy: academic plans only for academic addresses. */
function activePlans_(email) {
  var sheet = SpreadsheetApp.getActive().getSheetByName(CONFIG.PLANS_SHEET);
  if (!sheet || sheet.getLastRow() < 2) return [];
  var academic = !!email && isAcademic_(email);
  var plans = [];
  for (var r = 2; r <= sheet.getLastRow(); r++) {
    var p = readRow_(sheet, r);
    var days = Number(p.Days), amount = Number(p.AmountINR);
    var audience = String(p.Audience || '').trim().toLowerCase();
    if (audience === 'academic' && !academic) continue;
    if (p.PlanID && String(p.Active).toUpperCase() === 'TRUE' && days > 0 && amount > 0) {
      plans.push({ id: p.PlanID, name: p.Name, days: days, amount_inr: amount, description: p.Description,
                   academic: audience === 'academic' });
    }
  }
  return plans;
}

/** Audience of a plan by ID, active or not ('' if the plan is gone). */
function planAudience_(planId) {
  var sheet = SpreadsheetApp.getActive().getSheetByName(CONFIG.PLANS_SHEET);
  if (!sheet || sheet.getLastRow() < 2) return '';
  var row = findRow_(sheet, 'PlanID', planId);
  return row ? String(readRow_(sheet, row).Audience || '').trim().toLowerCase() : '';
}

function listPlans_(req) {
  if (!paymentsEnabled_()) return { ok: true, payments_enabled: false, plans: [] };
  var email = normEmail_(req && req.email);
  return { ok: true, payments_enabled: true, currency: CONFIG.CURRENCY, plans: activePlans_(email) };
}

function createPayment_(req) {
  var email = normEmail_(req.email);
  var bad = checkEmail_(email) || checkMachine_(req.machine_id);
  if (bad) return bad;
  if (!paymentsEnabled_()) return { ok: false, error: 'payments_off', message: 'Online payment is not available. Please email ' + CONFIG.ADMIN_EMAIL + '.' };
  var lic = sheet_();
  var row = findRow_(lic, 'Email', email);
  if (!row) return { ok: false, error: 'not_registered', message: 'No licence found for ' + email + '.' };
  var rec = readRow_(lic, row);
  if (rec.MachineID !== req.machine_id) return { ok: false, error: 'other_machine', message: 'Licence belongs to another computer.' };
  if (rec.Status === STATUS.BLOCKED) return { ok: false, error: 'blocked', message: 'This licence is suspended. Please contact ' + CONFIG.ADMIN_EMAIL + '.' };
  var plan = activePlans_(email).filter(function (p) { return p.id === req.plan_id; })[0];
  if (!plan) return { ok: false, error: 'bad_plan', message: 'That plan is no longer available. Please choose another.' };

  // Reuse an unpaid link for the same plan that is still fresh, instead of creating duplicates.
  var pay = paymentsSheet_();
  var cutoff = Date.now() - (CONFIG.PAYMENT_LINK_HOURS - 1) * 3600 * 1000;
  for (var r = 2; r <= pay.getLastRow(); r++) {
    var p = readRow_(pay, r);
    if (p.Email === email && p.PlanID === plan.id && p.Status === PAY.PENDING &&
        Number(p.AmountINR) === plan.amount_inr && new Date(p.CreatedAt).getTime() > cutoff) {
      return { ok: true, url: p.ShortURL, payment_link_id: p.PaymentLinkID, message: 'Complete the payment in your browser, then press Check again.' };
    }
  }

  var link = razorpay_('post', '/payment_links', {
    amount: Math.round(plan.amount_inr * 100),            // paise
    currency: CONFIG.CURRENCY,
    accept_partial: false,
    description: CONFIG.PRODUCT + ' licence - ' + plan.name,
    reference_id: 'SF' + Date.now() + Math.floor(Math.random() * 1000),
    expire_by: Math.floor(Date.now() / 1000) + CONFIG.PAYMENT_LINK_HOURS * 3600,
    customer: { name: rec.Name || email, email: email },
    notify: { email: true, sms: false },
    reminder_enable: false,
    notes: { email: email, machine_id: req.machine_id, plan_id: plan.id, days: String(plan.days) }
  });
  var payRec = {
    PaymentLinkID: link.id, Email: email, MachineID: req.machine_id, PlanID: plan.id, PlanName: plan.name,
    Days: String(plan.days), AmountINR: String(plan.amount_inr), Status: PAY.PENDING, ShortURL: link.short_url,
    CreatedAt: isoStr_(new Date()), PaidAt: '', RazorpayPaymentID: '', Notes: ''
  };
  pay.appendRow(PAYMENT_COLUMNS.map(function (c) { return payRec[c]; }));
  return { ok: true, url: link.short_url, payment_link_id: link.id, message: 'Complete the payment in your browser, then press Check again.' };
}

/**
 * Asks Razorpay about every PENDING payment (only this user's if email is given) and applies paid ones.
 * Runs under the script lock (doPost holds it; the trigger takes it), so a payment is applied only once.
 * Returns the number of payments applied.
 */
function applyPaidPayments_(email) {
  if (!paymentsEnabled_()) return 0;
  var pay = SpreadsheetApp.getActive().getSheetByName(CONFIG.PAYMENTS_SHEET);
  if (!pay || pay.getLastRow() < 2) return 0;
  var lic = sheet_();
  var applied = 0;
  for (var r = 2; r <= pay.getLastRow(); r++) {
    var p = readRow_(pay, r);
    if (p.Status !== PAY.PENDING || (email && p.Email !== email)) continue;
    var link;
    try {
      link = razorpay_('get', '/payment_links/' + encodeURIComponent(p.PaymentLinkID));
    } catch (err) {
      console.error('Razorpay lookup failed for ' + p.PaymentLinkID + ': ' + err);
      continue;   // try again next time
    }
    if (link.status === 'paid') {
      var paidId = link.payments && link.payments.length ? link.payments[link.payments.length - 1].payment_id : '';
      if (Number(link.amount_paid) < Math.round(Number(p.AmountINR) * 100) || link.currency !== CONFIG.CURRENCY) {
        writeCells_(pay, r, { Status: PAY.MISMATCH, RazorpayPaymentID: paidId,
                              Notes: 'Paid ' + link.amount_paid + ' ' + link.currency + ', expected ' + p.AmountINR + ' INR' });
        notifyAdmin_('Payment amount mismatch: ' + p.Email, 'Payment link ' + p.PaymentLinkID + ' needs a manual check.');
        continue;
      }
      var row = findRow_(lic, 'Email', p.Email);
      if (!row) {
        writeCells_(pay, r, { Status: PAY.PAID, PaidAt: isoStr_(new Date()), RazorpayPaymentID: paidId,
                              Notes: 'Licence row missing: apply by hand' });
        notifyAdmin_('Paid, but no licence row: ' + p.Email, 'Payment ' + paidId + ' for ' + p.PlanName + '.');
        continue;
      }
      var rec = readRow_(lic, row);
      var newExpiry = extendLicence_(lic, row, rec, Number(p.Days),
                                     'Paid INR ' + p.AmountINR + ' (' + p.PlanName + ') via Razorpay ' + paidId + ' on ' + today_());
      // An academic plan makes the licence academic; a standard (commercial) plan makes it standard.
      writeCells_(lic, row, { Tier: planAudience_(p.PlanID) === 'academic' ? TIER.ACADEMIC : TIER.STANDARD });
      writeCells_(pay, r, { Status: PAY.PAID, PaidAt: isoStr_(new Date()), RazorpayPaymentID: paidId });
      applied++;
      MailApp.sendEmail({
        to: p.Email,
        subject: CONFIG.PRODUCT + ' licence renewed until ' + newExpiry,
        body: 'Thank you for your payment of INR ' + p.AmountINR + ' (' + p.PlanName + ').\n\n' +
              'Your ' + CONFIG.PRODUCT + ' licence is now valid until ' + newExpiry + '. Open the program (or press ' +
              '"Check again") while connected to the internet to update it.\n\nRazorpay payment ID: ' + paidId +
              '\n\nFor a GST invoice, reply to this email.\n\nMETASPEQ - ' + CONFIG.ADMIN_EMAIL,
        replyTo: CONFIG.ADMIN_EMAIL,
        name: 'SpectraFind (Ayudyog Private Limited)'
      });
      notifyAdmin_('Payment received: ' + p.Email + ' - INR ' + p.AmountINR,
                   p.Email + ' paid for ' + p.PlanName + '. Licence extended to ' + newExpiry + '. Razorpay ' + paidId + '.');
    } else if (link.status === 'expired' || link.status === 'cancelled') {
      writeCells_(pay, r, { Status: link.status === 'expired' ? PAY.EXPIRED : PAY.CANCELLED });
    }
  }
  return applied;
}

/** Timed trigger (every 10 minutes) and admin menu item: apply payments even if the user never checks in. */
function sweepPendingPayments() {
  var lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    var n = applyPaidPayments_(null);
    try { SpreadsheetApp.getActive().toast(n + ' payment(s) applied.'); } catch (e) { /* no UI from a trigger */ }
    return n;
  } finally {
    lock.releaseLock();
  }
}

function installPaymentTrigger() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'sweepPendingPayments') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('sweepPendingPayments').timeBased().everyMinutes(10).create();
}

function razorpay_(method, path, body) {
  var p = PropertiesService.getScriptProperties();
  var opts = {
    method: method,
    muteHttpExceptions: true,
    headers: { Authorization: 'Basic ' + Utilities.base64Encode(p.getProperty('RAZORPAY_KEY_ID') + ':' + p.getProperty('RAZORPAY_KEY_SECRET')) }
  };
  if (body) { opts.contentType = 'application/json'; opts.payload = JSON.stringify(body); }
  var resp = UrlFetchApp.fetch(CONFIG.RAZORPAY_API + path, opts);
  var code = resp.getResponseCode();
  var data = JSON.parse(resp.getContentText() || '{}');
  if (code < 200 || code >= 300) {
    throw new Error('Razorpay ' + code + ': ' + (data.error && data.error.description ? data.error.description : resp.getContentText()));
  }
  return data;
}

function notifyAdmin_(subject, body) {
  MailApp.sendEmail({ to: CONFIG.ADMIN_EMAIL, subject: subject, body: body + '\n\n' + SpreadsheetApp.getActive().getUrl() });
}

function paymentsSheet_() {
  return SpreadsheetApp.getActive().getSheetByName(CONFIG.PAYMENTS_SHEET) || setupPaymentSheets_().payments;
}

/** Creates the Plans and Payments tabs. Example plans start inactive with no price: fill them in, tick Active. */
function setupPaymentSheets_() {
  var ss = SpreadsheetApp.getActive();
  var plans = ss.getSheetByName(CONFIG.PLANS_SHEET) || ss.insertSheet(CONFIG.PLANS_SHEET);
  if (plans.getLastRow() === 0) {
    plans.appendRow(PLAN_COLUMNS);
    plans.appendRow(['Q', '3 months', 90, '', 'FALSE', 'Fill in AmountINR (incl. GST) and set Active to TRUE']);
    plans.appendRow(['Y', '1 year', 365, '', 'FALSE', 'Fill in AmountINR (incl. GST) and set Active to TRUE']);
    plans.setFrozenRows(1);
    plans.getRange(1, 1, 1, PLAN_COLUMNS.length).setFontWeight('bold');
  }
  var payments = ss.getSheetByName(CONFIG.PAYMENTS_SHEET) || ss.insertSheet(CONFIG.PAYMENTS_SHEET);
  if (payments.getLastRow() === 0) {
    payments.appendRow(PAYMENT_COLUMNS);
    payments.setFrozenRows(1);
    payments.getRange(1, 1, 1, PAYMENT_COLUMNS.length).setFontWeight('bold');
    payments.getRange('A:M').setNumberFormat('@');
  }
  return { plans: plans, payments: payments };
}

function setupAll() {
  setupLicenseSheet();
  setupPaymentSheets_();
  academicSheet_();
}

/** The Academic tab logs every free academic project licence. */
function academicSheet_() {
  var ss = SpreadsheetApp.getActive();
  var sheet = ss.getSheetByName(CONFIG.ACADEMIC_SHEET) || ss.insertSheet(CONFIG.ACADEMIC_SHEET);
  if (sheet.getLastRow() === 0) {
    sheet.appendRow(ACADEMIC_COLUMNS);
    sheet.setFrozenRows(1);
    sheet.getRange(1, 1, 1, ACADEMIC_COLUMNS.length).setFontWeight('bold');
    sheet.getRange('A:H').setNumberFormat('@');
  }
  return sheet;
}

// ───────────────────────────── sheet helpers ─────────────────────────────

function sheet_() {
  return SpreadsheetApp.getActive().getSheetByName(CONFIG.SHEET_NAME) || setupLicenseSheet();
}

function columnsFor_(sheet) {
  var name = sheet.getName();
  if (name === CONFIG.PAYMENTS_SHEET) return PAYMENT_COLUMNS;
  if (name === CONFIG.PLANS_SHEET) return PLAN_COLUMNS;
  if (name === CONFIG.ACADEMIC_SHEET) return ACADEMIC_COLUMNS;
  return COLUMNS;
}

function headerIndex_(sheet) {
  var header = sheet.getRange(1, 1, 1, sheet.getLastColumn()).getValues()[0];
  var idx = {};
  header.forEach(function (h, i) { idx[String(h).trim()] = i + 1; });
  // Sheets set up by an earlier version lack the later columns: add them to the header once.
  var next = header.length;
  columnsFor_(sheet).forEach(function (c) {
    if (!idx[c] && LATER_COLUMNS.indexOf(c) >= 0) {
      next += 1;
      sheet.getRange(1, next).setValue(c);
      idx[c] = next;
    }
  });
  columnsFor_(sheet).forEach(function (c) {
    if (!idx[c]) throw new Error('Column "' + c + '" is missing from the ' + sheet.getName() + ' tab');
  });
  return idx;
}

function findRow_(sheet, column, value) {
  if (!value || sheet.getLastRow() < 2) return 0;
  var col = headerIndex_(sheet)[column];
  var values = sheet.getRange(2, col, sheet.getLastRow() - 1, 1).getValues();
  var want = String(value).trim().toLowerCase();
  for (var i = 0; i < values.length; i++) {
    if (String(values[i][0]).trim().toLowerCase() === want) return i + 2;
  }
  return 0;
}

function readRow_(sheet, row) {
  var idx = headerIndex_(sheet);
  var values = sheet.getRange(row, 1, 1, sheet.getLastColumn()).getValues()[0];
  var rec = {};
  columnsFor_(sheet).forEach(function (c) {
    var v = values[idx[c] - 1];
    rec[c] = v instanceof Date ? dateStr_(v) : String(v === null || v === undefined ? '' : v).trim();
  });
  if (sheet.getName() === CONFIG.SHEET_NAME) rec.Status = (rec.Status || STATUS.TRIAL).toUpperCase();
  return rec;
}

function writeCells_(sheet, row, fields) {
  var idx = headerIndex_(sheet);
  Object.keys(fields).forEach(function (k) {
    sheet.getRange(row, idx[k]).setValue(fields[k]);
  });
}

// ───────────────────────────── small utilities ─────────────────────────────

function normEmail_(s) { return String(s || '').trim().toLowerCase(); }

function checkEmail_(email) {
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    return { ok: false, error: 'bad_email', message: 'Please enter a valid email address.' };
  }
  var domain = email.split('@')[1];
  if (CONFIG.ALLOWED_EMAIL_DOMAINS.length && CONFIG.ALLOWED_EMAIL_DOMAINS.indexOf(domain) < 0 && !isAcademic_(email)) {
    return { ok: false, error: 'bad_domain',
             message: 'Please register with a Gmail address (@gmail.com), or your university or research-institute address.' };
  }
  return null;
}

/** True for addresses at academic domains: built-in suffixes plus the ACADEMIC_DOMAINS Script property. */
function isAcademic_(email) {
  var domain = String(email || '').toLowerCase().split('@')[1] || '';
  if (!domain) return false;
  var extra = String(PropertiesService.getScriptProperties().getProperty('ACADEMIC_DOMAINS') || '')
    .split(',').map(function (x) { return x.trim().toLowerCase(); }).filter(String);
  var list = CONFIG.ACADEMIC_DOMAIN_SUFFIXES.concat(extra);
  for (var i = 0; i < list.length; i++) {
    var d = list[i];
    if (d.charAt(0) === '.') {
      if (domain.slice(-d.length) === d) return true;
    } else if (domain === d || domain.slice(-(d.length + 1)) === '.' + d) {
      return true;
    }
  }
  return false;
}

function checkMachine_(id) {
  if (!/^[0-9a-f]{32}$/.test(String(id || ''))) {
    return { ok: false, error: 'bad_machine', message: 'Invalid computer ID.' };
  }
  return null;
}

function clip_(s, n) { return String(s === null || s === undefined ? '' : s).slice(0, n || 200); }

function appendNote_(notes, line) { return notes ? notes + '; ' + line : line; }

function sha256Hex_(s) {
  return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, s, Utilities.Charset.UTF_8)
    .map(function (b) { return ('0' + (b & 0xff).toString(16)).slice(-2); }).join('');
}

function addDays_(d, n) { var x = new Date(d.getTime()); x.setDate(x.getDate() + n); return x; }

function tz_() { return Session.getScriptTimeZone() || 'Asia/Kolkata'; }

function dateStr_(d) { return Utilities.formatDate(d, tz_(), 'yyyy-MM-dd'); }

function today_() { return dateStr_(new Date()); }

function isoStr_(d) { return Utilities.formatDate(d, tz_(), "yyyy-MM-dd'T'HH:mm:ssXXX"); }
