// Local stand-in for the deployed Apps Script web app, for tests only.
//
// Runs the REAL license_server/Code.gs in a Node vm with small fakes of the Apps Script services
// (SpreadsheetApp, CacheService, MailApp, Utilities, ...), and serves it over HTTP:
//   POST /exec   -> doPost (what the desktop app calls)
//   POST /admin  -> test hooks: {op: "mails"|"rows"|"set"|"menu"|"clear_cache", ...}
//
// Usage: node tests/fake_appsscript_server.js <port> <private_key_pkcs8_base64_file>
// Like Google Sheets, cells that look like dates or numbers are converted unless the column is text-formatted.

const fs = require('fs');
const path = require('path');
const http = require('http');
const vm = require('vm');
const crypto = require('crypto');

const [port, keyFile] = process.argv.slice(2);
const TZ = 'Asia/Kolkata';

// ---------- fake spreadsheet ----------
class Range {
  constructor(sheet, row, col, nr, nc) { Object.assign(this, { sheet, row, col, nr, nc }); }
  getValues() {
    const out = [];
    for (let r = 0; r < this.nr; r++) {
      const line = [];
      for (let c = 0; c < this.nc; c++) {
        const v = (this.sheet.rows[this.row - 1 + r] || [])[this.col - 1 + c];
        line.push(v === undefined ? '' : v);
      }
      out.push(line);
    }
    return out;
  }
  setValue(v) { this.sheet.set(this.row, this.col, v); return this; }
  setNumberFormat(f) { for (let c = this.col; c < this.col + this.nc; c++) this.sheet.formats[c] = f; return this; }
  setFontWeight() { return this; }
  getRow() { return this.row; }
  getNumRows() { return this.nr; }
}

class Sheet {
  constructor(name) { this.name = name; this.rows = []; this.formats = {}; this.active = null; }
  getName() { return this.name; }
  getLastRow() { return this.rows.length; }
  getLastColumn() { return Math.max(0, ...this.rows.map(r => r.length)); }
  coerce(col, v) {
    if (this.formats[col] === '@' || typeof v !== 'string') return v;
    if (/^\d{4}-\d{2}-\d{2}$/.test(v)) return new Date(v + 'T00:00:00+05:30');   // Sheets turns this into a Date
    if (/^-?\d+(\.\d+)?$/.test(v) && v.length < 16) return Number(v);
    return v;
  }
  set(row, col, v) {
    while (this.rows.length < row) this.rows.push([]);
    this.rows[row - 1][col - 1] = this.coerce(col, v);
  }
  appendRow(values) { const r = this.rows.length + 1; values.forEach((v, i) => this.set(r, i + 1, v)); }
  getRange(a, b, c, d) {
    if (typeof a === 'string') {           // only "E:G"-style column ranges are used
      const [s, e] = a.split(':').map(x => x.charCodeAt(0) - 64);
      return new Range(this, 1, s, 1000, e - s + 1);
    }
    return new Range(this, a, b, c || 1, d || 1);
  }
  setFrozenRows() {}
  getActiveRange() { return this.active; }
}

const ss = {
  sheets: {},
  getSheetByName(n) { return this.sheets[n] || null; },
  insertSheet(n) { return (this.sheets[n] = new Sheet(n)); },
  getUrl() { return 'https://docs.google.com/spreadsheets/d/FAKE/edit'; },
  toast() {},
  activeSheet: null,
};

// ---------- fake services ----------
const mails = [];
const cacheStore = new Map();
const props = { LICENSE_PRIVATE_KEY: fs.readFileSync(keyFile, 'utf8').trim(),
                RAZORPAY_KEY_ID: 'rzp_test_FAKE', RAZORPAY_KEY_SECRET: 'fake_secret' };

// ---------- fake Razorpay payment-links API ----------
const rzpLinks = {};
let rzpSeq = 0;
function rzpFetch(url, opts) {
  const auth = (opts.headers || {}).Authorization || '';
  const ok = auth === 'Basic ' + Buffer.from('rzp_test_FAKE:fake_secret').toString('base64');
  const out = (code, obj) => ({ getResponseCode: () => code, getContentText: () => JSON.stringify(obj) });
  if (!ok) return out(401, { error: { description: 'Authentication failed' } });
  const m = url.match(/\/v1\/payment_links(?:\/([^/?]+))?$/);
  if (!m) return out(404, { error: { description: 'not found' } });
  if (opts.method === 'post') {
    const b = JSON.parse(opts.payload);
    if (!Number.isInteger(b.amount) || b.amount < 100 || b.currency !== 'INR' || !b.reference_id || b.reference_id.length > 40)
      return out(400, { error: { description: 'bad request' } });
    const id = 'plink_' + (++rzpSeq);
    rzpLinks[id] = { id, amount: b.amount, amount_paid: 0, currency: b.currency, status: 'created',
                     short_url: 'https://rzp.io/i/' + id, notes: b.notes, customer: b.customer, payments: null };
    return out(200, rzpLinks[id]);
  }
  const link = rzpLinks[decodeURIComponent(m[1] || '')];
  return link ? out(200, link) : out(400, { error: { description: 'The id provided does not exist' } });
}
const signed = buf => Array.from(buf, b => (b > 127 ? b - 256 : b));
const toBuf = x => Array.isArray(x) ? Buffer.from(x.map(b => b & 255)) : Buffer.from(String(x), 'utf8');

function fmtDate(d, tz, fmt) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA', {
    timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
    second: '2-digit', hourCycle: 'h23' }).formatToParts(d).map(x => [x.type, x.value]));
  const day = `${p.year}-${p.month}-${p.day}`;
  if (fmt === 'yyyy-MM-dd') return day;
  return `${day}T${p.hour}:${p.minute}:${p.second}+05:30`;
}

const sandbox = {
  console,
  SpreadsheetApp: {
    getActive: () => ss,
    getActiveSheet: () => ss.activeSheet,
    getUi: () => ({ alert: m => { throw new Error('UI alert: ' + m); } }),
  },
  CacheService: { getScriptCache: () => ({
    get: k => { const e = cacheStore.get(k); return e && e.exp > Date.now() ? e.v : null; },
    put: (k, v, ttl) => cacheStore.set(k, { v: String(v), exp: Date.now() + ttl * 1000 }),
    remove: k => cacheStore.delete(k),
  }) },
  LockService: { getScriptLock: () => ({ waitLock() {}, releaseLock() {} }) },
  PropertiesService: { getScriptProperties: () => ({ getProperty: k => props[k] || null }) },
  MailApp: { sendEmail: m => mails.push(m) },
  Session: { getScriptTimeZone: () => TZ },
  UrlFetchApp: { fetch: rzpFetch },
  ScriptApp: { getProjectTriggers: () => [], newTrigger: () => ({ timeBased: () => ({ everyMinutes: () => ({ create() {} }) }) }) },
  ContentService: {
    MimeType: { JSON: 'json' },
    createTextOutput: t => ({ text: t, setMimeType() { return this; } }),
  },
  Utilities: {
    Charset: { UTF_8: 'utf8' },
    DigestAlgorithm: { SHA_256: 'sha256' },
    computeDigest: (alg, s) => signed(crypto.createHash('sha256').update(toBuf(s)).digest()),
    computeRsaSha256Signature: (value, pem) => signed(crypto.sign('sha256', toBuf(value), crypto.createPrivateKey(pem))),
    base64EncodeWebSafe: x => toBuf(x).toString('base64').replace(/\+/g, '-').replace(/\//g, '_'),
    base64Encode: x => toBuf(x).toString('base64'),
    formatDate: fmtDate,
  },
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'license_server', 'Code.gs'), 'utf8'), sandbox);
sandbox.setupAll();

// ---------- admin hooks ----------
function admin(req) {
  const sheet = ss.getSheetByName('Licenses');
  switch (req.op) {
    case 'mails': return mails;
    case 'rows': return sheet.rows.map(r => r.map(v => (v instanceof Date ? 'DATE:' + fmtDate(v, TZ, 'yyyy-MM-dd') : v)));
    case 'set': {   // {email, column, value}
      const row = sandbox.findRow_(sheet, 'Email', req.email);
      sandbox.writeCells_(sheet, row, { [req.column]: req.value });
      return { row };
    }
    case 'menu': {  // {email, fn}: select the licence row, then run a menu function
      const row = sandbox.findRow_(sheet, 'Email', req.email);
      ss.activeSheet = sheet; sheet.active = new Range(sheet, row, 1, 1, 1);
      sandbox[req.fn]();
      return { row };
    }
    case 'clear_cache': cacheStore.clear(); return {};
    case 'plans': {   // {rows: [[PlanID, Name, Days, AmountINR, Active, Description, Audience?], ...]} replaces the plans
      const plans = ss.getSheetByName('Plans');
      plans.rows = plans.rows.slice(0, 1);
      req.rows.forEach(r => plans.appendRow(r));
      return {};
    }
    case 'payments': return ss.getSheetByName('Payments').rows;
    case 'rzp_links': return rzpLinks;
    case 'rzp_set': {  // {id, status, amount_paid?}: simulate the customer paying (or the link expiring)
      const l = rzpLinks[req.id];
      l.status = req.status;
      if (req.status === 'paid') {
        l.amount_paid = req.amount_paid === undefined ? l.amount : req.amount_paid;
        l.payments = [{ payment_id: 'pay_' + req.id.slice(6), amount: l.amount_paid, status: 'captured' }];
      }
      return l;
    }
    case 'sweep': return { applied: sandbox.sweepPendingPayments() };
    case 'disable_payments': delete props.RAZORPAY_KEY_ID; return {};
    case 'enable_payments': props.RAZORPAY_KEY_ID = 'rzp_test_FAKE'; return {};
    case 'set_prop': props[req.key] = req.value; return {};
    case 'sheet': { const s = ss.getSheetByName(req.name); return s ? s.rows : null; }
    case 'drop_column': {   // {name, column}: remove a column, as in a sheet set up by an older version
      const s = ss.getSheetByName(req.name);
      const i = s.rows[0].indexOf(req.column);
      if (i >= 0) s.rows.forEach(r => r.splice(i, 1));
      return { index: i };
    }
    default: throw new Error('unknown op ' + req.op);
  }
}

http.createServer((req, res) => {
  let body = '';
  req.on('data', c => (body += c));
  req.on('end', () => {
    try {
      let out;
      if (req.url === '/exec') out = sandbox.doPost({ postData: { contents: body } }).text;
      else if (req.url === '/admin') out = JSON.stringify(admin(JSON.parse(body)));
      else { res.writeHead(404); return res.end(); }
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(out);
    } catch (e) {
      res.writeHead(500); res.end(String(e.stack || e));
    }
  });
}).listen(Number(port), '127.0.0.1', () => console.log('ready'));
