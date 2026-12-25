"""End-to-end licence tests: the real license_server/Code.gs (run by Node in a fake Apps Script runtime)
talking over HTTP to the real Python LicenceClient.

    python -m unittest tests.test_license_flow -v       (needs node and the `cryptography` package)

No Google account or network is used: a throwaway key pair is generated per run.
"""

import base64
import json
import os
import shutil
import socket
import subprocess
import tempfile
import unittest
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from auth.license_client import LicenceClient, ServerRefused, ServerUnavailable
from config import license_config

license_config.PUBLIC_IP_URL = ""   # tests make no outside network calls

ROOT = Path(__file__).resolve().parent.parent
IST = timezone(timedelta(hours=5, minutes=30))


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class LicenceFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="sf-licence-test-"))
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        der = key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption())
        (cls.tmp / "priv.txt").write_text(base64.b64encode(der).decode())
        cls.public_pem = key.public_key().public_bytes(serialization.Encoding.PEM,
                                                       serialization.PublicFormat.SubjectPublicKeyInfo)
        cls.port = _free_port()
        env = dict(os.environ, TZ="Asia/Kolkata")
        cls.server = subprocess.Popen(
            ["node", str(ROOT / "tests" / "fake_appsscript_server.js"), str(cls.port), str(cls.tmp / "priv.txt")],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        assert cls.server.stdout.readline().strip() == "ready", cls.server.stderr.read()
        cls.url = f"http://127.0.0.1:{cls.port}/exec"

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait(5)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---------- helpers ----------

    def admin(self, **req):
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}/admin", data=json.dumps(req).encode(), method="POST")
        with urllib.request.urlopen(r, timeout=10) as resp:
            return json.loads(resp.read())

    def client(self, machine, name, url=None):
        os.environ["SPECTRAFIND_MACHINE_ID"] = machine
        c = LicenceClient(server_url=self.url if url is None else url, public_key_pem=self.public_pem,
                          store_dir=self.tmp / name)
        os.environ.pop("SPECTRAFIND_MACHINE_ID")
        return c

    def last_code(self, email):
        for m in reversed(self.admin(op="mails")):
            if m["to"] == email:
                return m["subject"].rsplit(" ", 1)[-1]
        self.fail(f"no code mailed to {email}")

    def register(self, c, email, name="Test User"):
        c.request_code(email)
        return c.verify_code(email, self.last_code(email), name, "Test Org")

    def today_ist(self):
        return datetime.now(IST).date()

    # ---------- scenarios (run in order) ----------

    def test_1_trial_registration_offline_use_and_tamper(self):
        c = self.client("machine-A", "pcA")
        self.assertEqual(c.state().reason, "none")

        with self.assertRaises(ServerRefused) as e:
            c.request_code("someone@yahoo.com")
        self.assertEqual(e.exception.code, "bad_domain")

        c.request_code("alice@gmail.com")
        with self.assertRaises(ServerRefused) as e:
            c.request_code("alice@gmail.com")
        self.assertEqual(e.exception.code, "too_soon")
        with self.assertRaises(ServerRefused) as e:
            c.verify_code("alice@gmail.com", "000000")
        self.assertEqual(e.exception.code, "code_wrong")

        state, msg = c.verify_code("alice@gmail.com", self.last_code("alice@gmail.com"), "Alice", "Lab A")
        self.assertTrue(state.valid, state.reason)
        self.assertEqual(state.status, "TRIAL")
        self.assertEqual(state.expiry, self.today_ist() + timedelta(days=29))
        self.assertEqual(state.days_left(self.today_ist()), 30)
        self.assertIn("30-day", msg)

        rows = self.admin(op="rows")
        header, row = rows[0], rows[1]
        rec = dict(zip(header, row))
        self.assertEqual(rec["Email"], "alice@gmail.com")
        self.assertEqual(rec["Status"], "TRIAL")
        self.assertEqual(rec["MachineID"], c.machine_id)            # stayed text, not a number
        self.assertFalse(str(rec["Expiry"]).startswith("DATE:"))   # text-formatted column kept as text
        self.assertEqual(rec["AppVersion"], "3.18")

        # Offline relaunch: server unreachable, licence still valid.
        offline = self.client("machine-A", "pcA", url="http://127.0.0.1:9/exec")
        self.assertTrue(offline.state().valid)
        with self.assertRaises(ServerUnavailable):
            offline.checkin()
        self.assertTrue(offline.state().valid)

        # Same files on another computer: rejected.
        shutil.copytree(self.tmp / "pcA", self.tmp / "pcA-copy")
        self.assertEqual(self.client("machine-Z", "pcA-copy").state().reason, "invalid")

        # Edited licence (expiry pushed out): signature check fails.
        store = json.loads(c.licence_path.read_text())
        payload = json.loads(base64.urlsafe_b64decode(store["licence"]["payload"] + "=="))
        payload["expiry"] = "2099-12-31"
        store["licence"]["payload"] = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
        tampered = self.tmp / "pcA-tampered"
        tampered.mkdir()
        (tampered / "licence.json").write_text(json.dumps(store))
        self.assertEqual(self.client("machine-A", "pcA-tampered").state().reason, "invalid")

        # Clock wound back two days below the last time the app ran.
        self.assertEqual(c.state(now=datetime.now(timezone.utc) - timedelta(days=3)).reason, "clock")

    def test_2_one_trial_per_computer(self):
        c = self.client("machine-A", "pcA-second-gmail")
        with self.assertRaises(ServerRefused) as e:
            self.register(c, "alice.other@gmail.com")
        self.assertEqual(e.exception.code, "machine_used")

    def test_3_expiry_renewal_request_and_extension(self):
        c = self.client("machine-A", "pcA")
        yesterday = (self.today_ist() - timedelta(days=1)).isoformat()
        self.admin(op="set", email="alice@gmail.com", column="Expiry", value=yesterday)
        state = c.checkin()
        self.assertFalse(state.valid)
        self.assertEqual(state.reason, "expired")
        self.assertEqual(c.state().reason, "expired")   # also when relaunched offline

        msg = c.request_renewal("Please renew for one year")
        self.assertIn("info@metaspeq.com", msg)
        mail = self.admin(op="mails")[-1]
        self.assertEqual(mail["to"], "info@metaspeq.com")
        self.assertEqual(mail["replyTo"], "alice@gmail.com")
        self.assertIn("Please renew for one year", mail["body"])
        rec = dict(zip(*self.admin(op="rows")[:2]))
        self.assertTrue(rec["RenewalRequestedAt"])

        self.admin(op="menu", email="alice@gmail.com", fn="extend30")
        state = c.checkin()
        self.assertTrue(state.valid, state.reason)
        self.assertEqual(state.status, "ACTIVE")
        self.assertEqual(state.days_left(self.today_ist()), 30)

        self.admin(op="menu", email="alice@gmail.com", fn="extend365")   # while still running: adds on
        self.assertEqual(c.checkin().days_left(self.today_ist()), 395)

    def test_4_block_and_unblock(self):
        c = self.client("machine-A", "pcA")
        self.admin(op="menu", email="alice@gmail.com", fn="blockSelected")
        self.assertEqual(c.checkin().reason, "blocked")
        self.admin(op="menu", email="alice@gmail.com", fn="unblockSelected")
        self.assertTrue(c.checkin().valid)

    def test_5_move_licence_to_new_computer(self):
        old = self.client("machine-A", "pcA")
        new = self.client("machine-B", "pcB")
        self.admin(op="clear_cache")
        with self.assertRaises(ServerRefused) as e:          # not released yet
            self.register(new, "alice@gmail.com")
        self.assertEqual(e.exception.code, "other_machine")

        self.admin(op="menu", email="alice@gmail.com", fn="releaseMachine")
        self.admin(op="clear_cache")
        state, _ = self.register(new, "alice@gmail.com")
        self.assertTrue(state.valid)
        self.assertEqual(state.days_left(self.today_ist()), 395)   # keeps the paid expiry

        with self.assertRaises(ServerRefused) as e:          # old PC is cut off at its next check-in
            old.checkin()
        self.assertEqual(e.exception.code, "other_machine")
        self.assertEqual(old.state().reason, "none")

    def test_6_online_payment_with_razorpay(self):
        bob = self.client("machine-C", "pcC")
        self.register(bob, "bob@gmail.com", "Bob")
        self.assertEqual(bob.list_plans(), [])        # example plans start inactive with no price

        self.admin(op="plans", rows=[["Q", "3 months", 90, 2000, "TRUE", ""],
                                     ["Y", "1 year", 365, 6000, True, "best value"],
                                     ["X", "old plan", 30, 500, "FALSE", ""]])
        plans = bob.list_plans()
        self.assertEqual([(p["id"], p["days"], p["amount_inr"]) for p in plans], [("Q", 90, 2000), ("Y", 365, 6000)])

        self.admin(op="set", email="bob@gmail.com", column="Expiry",
                   value=(self.today_ist() - timedelta(days=3)).isoformat())
        self.assertEqual(bob.checkin().reason, "expired")

        with self.assertRaises(ServerRefused) as e:
            bob.create_payment("X")
        self.assertEqual(e.exception.code, "bad_plan")

        url = bob.create_payment("Y")
        self.assertTrue(url.startswith("https://rzp.io/i/plink_"))
        link_id = url.rsplit("/", 1)[-1]
        link = self.admin(op="rzp_links")[link_id]
        self.assertEqual((link["amount"], link["currency"]), (600000, "INR"))   # paise
        self.assertEqual(link["notes"]["email"], "bob@gmail.com")
        self.assertEqual(bob.create_payment("Y"), url)                         # unpaid link is reused
        self.assertEqual(bob.checkin().reason, "expired")                       # not paid yet

        self.admin(op="rzp_set", id=link_id, status="paid")
        state = bob.checkin()
        self.assertTrue(state.valid, state.reason)
        self.assertEqual(state.status, "ACTIVE")
        self.assertEqual(state.days_left(self.today_ist()), 365)
        pay = dict(zip(*self.admin(op="payments")[:2]))
        self.assertEqual(pay["Status"], "PAID")
        self.assertEqual(pay["RazorpayPaymentID"], "pay_" + link_id[6:])
        mails = self.admin(op="mails")
        self.assertTrue(any(m["to"] == "bob@gmail.com" and "renewed until" in m["subject"] for m in mails))
        self.assertTrue(any(m["to"] == "info@metaspeq.com" and m["subject"].startswith("Payment received") for m in mails))
        self.assertEqual(bob.checkin().days_left(self.today_ist()), 365)        # applied only once
        self.assertEqual(self.admin(op="sweep")["applied"], 0)

        # Underpaid link: flagged for a manual check, licence untouched.
        short = bob.create_payment("Q").rsplit("/", 1)[-1]
        self.admin(op="rzp_set", id=short, status="paid", amount_paid=100)
        self.assertEqual(self.admin(op="sweep")["applied"], 0)
        self.assertEqual(self.admin(op="payments")[-1][7], "AMOUNT_MISMATCH")
        self.assertEqual(bob.checkin().days_left(self.today_ist()), 365)

        # Paid while the app is closed: the 10-minute sweep applies it; extends from the current expiry.
        q = bob.create_payment("Q").rsplit("/", 1)[-1]
        self.admin(op="rzp_set", id=q, status="paid")
        self.assertEqual(self.admin(op="sweep")["applied"], 1)
        self.assertEqual(bob.checkin().days_left(self.today_ist()), 455)

        # A link left unpaid until it expires is marked EXPIRED.
        old = bob.create_payment("Y").rsplit("/", 1)[-1]
        self.admin(op="rzp_set", id=old, status="expired")
        self.admin(op="sweep")
        self.assertEqual(self.admin(op="payments")[-1][7], "EXPIRED")

        # Suspended licences cannot pay; payments switched off hides the plans.
        self.admin(op="menu", email="bob@gmail.com", fn="blockSelected")
        with self.assertRaises(ServerRefused) as e:
            bob.create_payment("Y")
        self.assertEqual(e.exception.code, "blocked")
        self.admin(op="disable_payments")
        self.assertEqual(bob.list_plans(), [])

    def test_7_academic_licences(self):
        today = self.today_ist()
        # Gmail users are standard and cannot get academic licences.
        carl = self.client("machine-E", "pcE")
        state, _ = self.register(carl, "carl@gmail.com", "Carl")
        self.assertEqual((state.tier, carl.academic_eligible), ("standard", False))
        with self.assertRaises(ServerRefused) as e:
            carl.request_academic("IIT Bombay", "Prof. X", "NIR of soils", 183)
        self.assertEqual(e.exception.code, "not_academic")

        # Other company domains cannot register; academic domains can, and get an academic trial.
        x = self.client("machine-F", "pcF")
        with self.assertRaises(ServerRefused) as e:
            x.request_code("someone@company.com")
        self.assertEqual(e.exception.code, "bad_domain")
        asha = self.client("machine-G", "pcG")
        state, _ = self.register(asha, "asha@chem.iitb.ac.in", "Asha")
        self.assertEqual((state.status, state.tier, asha.academic_eligible), ("TRIAL", "academic", True))
        self.assertEqual(state.days_left(today), 30)

        # Free project licence: extends the trial; a second one only in the last 30 days.
        with self.assertRaises(ServerRefused) as e:
            asha.request_academic("IIT Bombay", "Prof. Rao", "", 183)
        self.assertEqual(e.exception.code, "bad_request")
        state, msg = asha.request_academic("IIT Bombay", "Prof. Rao", "NIR moisture in rice", 183)
        self.assertTrue(state.valid)
        self.assertEqual((state.status, state.tier), ("ACTIVE", "academic"))
        self.assertEqual(state.days_left(today), 30 + 183)
        self.assertIn("runs until", msg)
        log = self.admin(op="sheet", name="Academic")
        self.assertEqual(log[0][:5], ["RequestedAt", "Email", "Institution", "Supervisor", "Project"])
        self.assertEqual(log[-1][1:6], ["asha@chem.iitb.ac.in", "IIT Bombay", "Prof. Rao", "NIR moisture in rice", "183"])
        mails = self.admin(op="mails")
        self.assertTrue(any(m["to"] == "asha@chem.iitb.ac.in" and "academic licence until" in m["subject"] for m in mails))
        self.assertTrue(any(m["to"] == "info@metaspeq.com" and m["subject"].startswith("Academic licence granted") for m in mails))
        with self.assertRaises(ServerRefused) as e:
            asha.request_academic("IIT Bombay", "Prof. Rao", "Second project", 91)
        self.assertEqual(e.exception.code, "too_early")
        self.admin(op="set", email="asha@chem.iitb.ac.in", column="Expiry", value=(today + timedelta(days=9)).isoformat())
        state, _ = asha.request_academic("IIT Bombay", "Prof. Rao", "Second project", 1000)   # capped at 183
        self.assertEqual(state.days_left(today), 10 + 183)

        # Domains added on the server (Script property) count as academic without an app update.
        eth = self.client("machine-H", "pcH")
        with self.assertRaises(ServerRefused):
            eth.request_code("dr@chem.ethz.ch")
        self.admin(op="set_prop", key="ACADEMIC_DOMAINS", value="ethz.ch, .uni-heidelberg.de")
        state, _ = self.register(eth, "dr@chem.ethz.ch", "Dr E")
        self.assertEqual(state.tier, "academic")

        # Academic plans are offered and sold only to academic addresses; the plan bought sets the tier.
        self.admin(op="enable_payments")
        self.admin(op="plans", rows=[["Y", "1 year", 365, 39999, "TRUE", "standard"],
                                     ["A", "1 year", 365, 1999, "TRUE", "academic plan", "academic"]])
        self.assertEqual([(p["id"], p["academic"]) for p in asha.list_plans()], [("Y", False), ("A", True)])
        self.assertEqual([p["id"] for p in carl.list_plans()], ["Y"])
        self.assertEqual([p["id"] for p in carl._call("list_plans")["plans"]], ["Y"])   # older apps send no e-mail
        with self.assertRaises(ServerRefused) as e:
            carl.create_payment("A")
        self.assertEqual(e.exception.code, "bad_plan")
        y = asha.create_payment("Y").rsplit("/", 1)[-1]
        self.admin(op="rzp_set", id=y, status="paid")
        self.assertEqual(asha.checkin().tier, "standard")        # paid commercial: reports unmarked
        a = asha.create_payment("A").rsplit("/", 1)[-1]
        self.admin(op="rzp_set", id=a, status="paid")
        self.assertEqual(asha.checkin().tier, "academic")

        # Admin menu can change the tier; sheets from older versions get the Tier column added.
        self.admin(op="menu", email="carl@gmail.com", fn="markAcademic")
        self.assertEqual(carl.checkin().tier, "academic")
        self.admin(op="menu", email="carl@gmail.com", fn="markStandard")
        self.assertEqual(carl.checkin().tier, "standard")
        self.assertGreaterEqual(self.admin(op="drop_column", name="Licenses", column="Tier")["index"], 0)
        self.assertEqual(carl.checkin().tier, "standard")
        self.assertIn("Tier", self.admin(op="rows")[0])


if __name__ == "__main__":
    unittest.main()
