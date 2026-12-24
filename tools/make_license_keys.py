"""Create the licence signing key pair (run ONCE, by a METASPEQ admin).

    python tools/make_license_keys.py

Writes
  * license_public_key.pem              -> project root; bundled into every build (safe to commit)
  * <out-dir>/spectrafind-license-private-key.txt  -> ONE line of base64; paste it into the Apps Script
                                           project's Script properties as LICENSE_PRIVATE_KEY, then
                                           keep the file somewhere safe (e.g. a password manager)
                                           and delete it from this computer.

Never commit, email or bundle the private key. Anyone holding it can issue licences.
Generating a new pair invalidates every licence already issued (users must re-activate online).
"""

import argparse
import base64
import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out-dir", default=str(Path.home()), help="where to write the private key file (default: home folder)")
    ap.add_argument("--force", action="store_true", help="overwrite an existing public key")
    args = ap.parse_args()

    pub_path = ROOT / "license_public_key.pem"
    priv_path = Path(args.out_dir).expanduser() / "spectrafind-license-private-key.txt"
    if pub_path.exists() and not args.force:
        print(f"{pub_path} already exists. Re-running would invalidate every issued licence; pass --force to do it anyway.")
        return 1
    if priv_path.exists():
        print(f"{priv_path} already exists; move it away first.")
        return 1

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    der = key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    fd = os.open(priv_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(base64.b64encode(der).decode() + "\n")
    pub_path.write_bytes(key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))

    print(f"Public key  : {pub_path}  (commit this)")
    print(f"Private key : {priv_path}  (owner-only file)")
    print("Next: Apps Script editor > Project Settings > Script properties > Add property")
    print("      name LICENSE_PRIVATE_KEY, value = the single line in the private key file.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
