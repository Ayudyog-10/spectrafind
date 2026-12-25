# auth/license_client.py
# ═══════════════════════════════════════════════════════════════════════
# Offline licence client (no UI).
#
# The app holds no Google credentials. It talks to the licence server (a Google Apps Script web app
# bound to the licence sheet) over HTTPS, and stores the signed licence the server returns. On every
# launch the licence is verified OFFLINE with the bundled RSA public key: signature, product,
# computer ID and expiry date. When the internet is available the app also checks in, which picks
# up renewals and blocks made in the sheet.
# ═══════════════════════════════════════════════════════════════════════

from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import socket
import subprocess
import sys
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

from config import license_config as cfg

CLOCK_TOLERANCE = timedelta(days=1)


class LicenceError(Exception):
    """The stored or received licence is not valid on this computer."""


class ServerUnavailable(Exception):
    """The licence server could not be reached (offline, timeout, not configured)."""


class ServerRefused(Exception):
    """The licence server answered with ok=false. ``code`` is its machine-readable error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass
class LicenceState:
    valid: bool
    reason: str = ""                 # why not valid: none | expired | blocked | invalid | clock
    payload: dict[str, Any] = field(default_factory=dict)

    @property
    def email(self) -> str:
        return self.payload.get("email", "")

    @property
    def status(self) -> str:
        return self.payload.get("status", "")

    @property
    def tier(self) -> str:
        """'academic' (teaching and non-commercial research) or 'standard'."""
        return "academic" if self.payload.get("tier") == "academic" else "standard"

    @property
    def is_academic(self) -> bool:
        return self.tier == "academic"

    @property
    def expiry(self) -> date | None:
        try:
            return date.fromisoformat(self.payload["expiry"])
        except Exception:
            return None

    def days_left(self, today: date | None = None) -> int:
        exp = self.expiry
        if exp is None:
            return 0
        return (exp - (today or date.today())).days + 1   # expiry day itself still counts


# ───────────────────────────── computer identity ─────────────────────────────

def _raw_machine_id() -> str:
    try:
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography",
                                0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                return str(winreg.QueryValueEx(k, "MachineGuid")[0])
        if sys.platform == "darwin":
            out = subprocess.run(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
                                 capture_output=True, text=True, timeout=5).stdout
            for line in out.splitlines():
                if "IOPlatformUUID" in line:
                    return line.split('"')[-2]
        for p in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
            if os.path.exists(p):
                return Path(p).read_text().strip()
    except Exception:
        pass
    return hex(uuid.getnode())   # last resort: MAC address


def machine_id() -> str:
    """32-hex-char anonymised computer ID (one-way hash; the raw ID never leaves the computer)."""
    override = os.environ.get("SPECTRAFIND_MACHINE_ID")   # tests only
    raw = override or _raw_machine_id()
    return hashlib.sha256(f"spectrafind:{raw}".encode()).hexdigest()[:32]


def local_ip() -> str:
    try:
        # No packet is sent: connecting a UDP socket only picks the outgoing interface.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return ""


def public_ip(timeout: float = 3.0) -> str:
    if not cfg.PUBLIC_IP_URL:
        return ""
    try:
        with urllib.request.urlopen(cfg.PUBLIC_IP_URL, timeout=timeout) as r:
            ip = r.read(64).decode().strip()
            socket.inet_pton(socket.AF_INET6 if ":" in ip else socket.AF_INET, ip)   # must be an IP
            return ip
    except Exception:
        return ""


# ───────────────────────────── client ─────────────────────────────

class LicenceClient:
    def __init__(self, server_url: str | None = None, public_key_pem: bytes | None = None,
                 store_dir: Path | None = None, transport=None):
        self.server_url = server_url if server_url is not None else cfg.LICENSE_SERVER_URL
        pem = public_key_pem if public_key_pem is not None else cfg.load_public_key_pem()
        self._public_key = serialization.load_pem_public_key(pem)
        self.store_dir = Path(store_dir) if store_dir else cfg.licence_dir()
        self._transport = transport or self._http_post
        self.machine_id = machine_id()

    # ---- storage ----

    @property
    def licence_path(self) -> Path:
        return self.store_dir / "licence.json"

    def _read_store(self) -> dict[str, Any]:
        try:
            return json.loads(self.licence_path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _write_store(self, data: dict[str, Any]) -> None:
        self.store_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.licence_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, self.licence_path)

    def forget(self) -> None:
        try:
            self.licence_path.unlink()
        except FileNotFoundError:
            pass

    @property
    def agreement_accepted(self) -> bool:
        return bool(self._read_store().get("agreement_accepted"))

    def accept_agreement(self) -> None:
        store = self._read_store()
        store["agreement_accepted"] = datetime.now(timezone.utc).isoformat()
        self._write_store(store)

    @property
    def saved_email(self) -> str:
        return self._read_store().get("email", "")

    # ---- verification (offline) ----

    def _verify(self, licence: dict[str, str]) -> dict[str, Any]:
        try:
            payload_b64 = licence["payload"]
            sig = base64.urlsafe_b64decode(licence["signature"] + "=" * (-len(licence["signature"]) % 4))
            self._public_key.verify(sig, payload_b64.encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
            payload = json.loads(base64.urlsafe_b64decode(payload_b64 + "=" * (-len(payload_b64) % 4)))
        except (KeyError, ValueError, TypeError, InvalidSignature) as e:
            raise LicenceError("The licence file is damaged or was not issued by METASPEQ.") from e
        if payload.get("product") != cfg.PRODUCT:
            raise LicenceError("This licence is for a different product.")
        if payload.get("machine_id") != self.machine_id:
            raise LicenceError("This licence was issued to a different computer.")
        return payload

    def state(self, now: datetime | None = None) -> LicenceState:
        """Current licence state, decided offline from the stored licence."""
        now = now or datetime.now(timezone.utc)
        store = self._read_store()
        lic = store.get("licence")
        if not lic:
            return LicenceState(False, "none")
        try:
            payload = self._verify(lic)
        except LicenceError:
            return LicenceState(False, "invalid")

        # Clock set back? Compare with when the licence was issued and the latest time we've seen.
        latest = max(_parse_ts(payload.get("issued_at")), _parse_ts(store.get("last_seen")))
        if now < latest - CLOCK_TOLERANCE:
            return LicenceState(False, "clock", payload)
        if now > _parse_ts(store.get("last_seen")):
            store["last_seen"] = now.isoformat()
            self._write_store(store)

        st = LicenceState(True, "", payload)
        if payload.get("status") == "BLOCKED":
            return LicenceState(False, "blocked", payload)
        exp = st.expiry
        if exp is None or now.astimezone().date() > exp:
            return LicenceState(False, "expired", payload)
        return st

    @property
    def academic_eligible(self) -> bool:
        """Whether the licence server recognised the registered address as academic."""
        store = self._read_store()
        if "academic_eligible" in store:
            return bool(store["academic_eligible"])
        return cfg.is_academic_email(store.get("email", ""))

    def _accept_server_licence(self, licence: dict[str, str], resp: dict[str, Any] | None = None) -> LicenceState:
        payload = self._verify(licence)
        store = self._read_store()
        store.update(licence=licence, email=payload.get("email", ""),
                     last_seen=datetime.now(timezone.utc).isoformat())
        if resp is not None and "academic_eligible" in resp:
            store["academic_eligible"] = bool(resp["academic_eligible"])
        self._write_store(store)
        return self.state()

    # ---- server calls ----

    def _device_fields(self) -> dict[str, str]:
        return {
            "machine_id": self.machine_id,
            "hostname": platform.node(),
            "local_ip": local_ip(),
            "public_ip": public_ip(),
            "app_version": cfg.APP_VERSION,
        }

    def _http_post(self, body: dict[str, Any]) -> dict[str, Any]:
        if not self.server_url:
            raise ServerUnavailable("The licence server address is not configured in this build.")
        req = urllib.request.Request(self.server_url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            # Apps Script answers a POST with a redirect to the result, which urllib follows as a GET.
            with urllib.request.urlopen(req, timeout=cfg.SERVER_TIMEOUT) as r:
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            raise ServerUnavailable("Could not reach the licence server. Check your internet connection.") from e

    def _call(self, action: str, **fields) -> dict[str, Any]:
        resp = self._transport({"action": action, **fields})
        if not resp.get("ok"):
            raise ServerRefused(resp.get("error", "error"), resp.get("message", "The licence server refused the request."))
        return resp

    def request_code(self, email: str) -> str:
        return self._call("request_code", email=email.strip().lower()).get("message", "")

    def verify_code(self, email: str, code: str, name: str = "", organisation: str = "") -> tuple[LicenceState, str]:
        resp = self._call("verify_code", email=email.strip().lower(), code=code.strip(),
                          name=name.strip(), organisation=organisation.strip(), **self._device_fields())
        return self._accept_server_licence(resp["licence"], resp), resp.get("message", "")

    def checkin(self) -> LicenceState:
        """Refresh the licence from the sheet. Raises ServerUnavailable when offline."""
        email = self.saved_email
        if not email:
            return self.state()
        try:
            resp = self._call("checkin", email=email, **self._device_fields())
        except ServerRefused as e:
            if e.code in ("not_registered", "other_machine"):
                # The licence was deleted or moved to another computer in the sheet.
                store = self._read_store()
                store.pop("licence", None)
                self._write_store(store)
            raise
        return self._accept_server_licence(resp["licence"], resp)

    def list_plans(self) -> list[dict[str, Any]]:
        """Active renewal plans, or [] when online payment is switched off on the server."""
        resp = self._call("list_plans", email=self.saved_email)
        return resp.get("plans", []) if resp.get("payments_enabled") else []

    def create_payment(self, plan_id: str) -> str:
        """Returns the Razorpay payment page URL for this licence and plan."""
        resp = self._call("create_payment", email=self.saved_email, machine_id=self.machine_id, plan_id=plan_id)
        url = resp.get("url", "")
        if not url.startswith("https://"):
            raise ServerRefused("bad_url", "The payment link could not be created. Please try again.")
        return url

    def request_academic(self, institution: str, supervisor: str, project: str, days: int) -> tuple[LicenceState, str]:
        """Free academic licence for one research project (academic e-mail addresses only)."""
        resp = self._call("request_academic", email=self.saved_email, machine_id=self.machine_id,
                          institution=institution.strip()[:150], supervisor=supervisor.strip()[:100],
                          project=project.strip()[:200], days=int(days))
        return self._accept_server_licence(resp["licence"], resp), resp.get("message", "")

    def request_renewal(self, message: str = "") -> str:
        resp = self._call("request_renewal", email=self.saved_email, machine_id=self.machine_id,
                          message=message[:1000])
        return resp.get("message", "")


def _parse_ts(s: str | None) -> datetime:
    if not s:
        return datetime.min.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.min.replace(tzinfo=timezone.utc)
