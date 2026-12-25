# config/license_config.py
# ═══════════════════════════════════════════════════════════════════════
# Licence settings baked into each build.
#
# Nothing here is secret: the public key can only VERIFY licences, and the server URL only
# accepts the four licence actions. The private key stays in the Apps Script project.
# ═══════════════════════════════════════════════════════════════════════

import os
import sys
from pathlib import Path

from config.settings import get_asset_path

PRODUCT = "SpectraFind"
APP_VERSION = "3.18"

# Ownership. SpectraFind is the intellectual property and a trademark of Ayudyog Private Limited.
OWNER = "Ayudyog Private Limited"
OWNER_PLACE = "Kolkata, India"
TRADEMARK = "SpectraFind\u2122 is a trademark of Ayudyog Private Limited, Kolkata, India."
COPYRIGHT = "\u00a9 2026 Ayudyog Private Limited. All rights reserved."

# Paste the Apps Script web-app URL (ending in /exec) here after deploying license_server/
# (see docs/LICENSING.md). The SPECTRAFIND_LICENSE_URL environment variable overrides it for testing.
DEFAULT_LICENSE_SERVER_URL = ""
LICENSE_SERVER_URL = os.environ.get("SPECTRAFIND_LICENSE_URL") or DEFAULT_LICENSE_SERVER_URL

SERVER_TIMEOUT = 15          # seconds
PUBLIC_IP_URL = "https://api.ipify.org"   # used only to record the public IP in the licence sheet; "" disables

RENEWAL_EMAIL = "info@metaspeq.com"

# Academic e-mail domains (the licence server has the same list plus any it is configured with; it decides).
ACADEMIC_DOMAIN_SUFFIXES = (".ac.in", ".edu", ".edu.in", ".res.in", ".ernet.in", ".ac.uk", ".edu.au", ".ac.nz",
                            ".ac.jp", ".edu.sg", ".ac.za", ".edu.cn", ".ac.cn", ".ac.kr", ".ac.id", ".edu.my",
                            ".ac.bd", ".edu.pk", ".ac.lk", ".edu.np", ".ac.th", ".ac.il", ".ac.at", ".edu.br")
ACADEMIC_PLAN_NOTE = "Academic licences: teaching and non-commercial research only."


def is_academic_email(email: str) -> bool:
    domain = str(email or "").strip().lower().rpartition("@")[2]
    return bool(domain) and domain.endswith(ACADEMIC_DOMAIN_SUFFIXES)
PUBLIC_KEY_FILE = "license_public_key.pem"


def load_public_key_pem() -> bytes:
    path = Path(get_asset_path(PUBLIC_KEY_FILE))
    if not path.exists():
        path = Path(__file__).resolve().parent / PUBLIC_KEY_FILE
    if not path.exists():
        raise FileNotFoundError(
            "This copy of SpectraFind was built without its licence public key (config/license_public_key.pem). "
            "Download the official installer, or see docs/LICENSING.md to build with your own key.")
    return path.read_bytes()


def licence_dir() -> Path:
    override = os.environ.get("SPECTRAFIND_LICENSE_DIR")
    if override:
        return Path(override)
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / "SpectraFind"
    return Path.home() / ".spectrafind"
