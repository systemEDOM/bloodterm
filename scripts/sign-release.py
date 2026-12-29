#!/usr/bin/env python3
"""Sign, verify and build SHA256SUMS.txt manifests for BloodTerm releases.

Release contract (repo systemEDOM/bloodterm):
  SHA256SUMS.txt      LF lines of "<64 lowercase hex>  <filename>"
  SHA256SUMS.txt.sig  64 raw Ed25519 bytes over the exact SHA256SUMS.txt bytes
                      (no hex, no envelope, no trailing newline)
  embedded public key RELEASE_SIGNING_PUBKEY_HEX in src/updater/updater.blood
                      (also pinned below as EMBEDDED_RELEASE_PUBKEY_HEX)

Usage:
  BLOODTERM_UPDATE_SIGNING_KEY=<unpadded base64url 32-byte seed> \\
    python scripts/sign-release.py sign <SHA256SUMS.txt> [<SHA256SUMS.txt.sig>]
  python scripts/sign-release.py verify <SHA256SUMS.txt> [<SHA256SUMS.txt.sig>]
  python scripts/sign-release.py manifest <out_dir_or_manifest> <asset> [<asset>...]
  python scripts/sign-release.py --help

Modes:
  sign      Ed25519-signs the exact manifest bytes with the offline release key and writes the
            64 raw signature bytes to <SHA256SUMS.txt.sig> by default. The seed comes from env
            BLOODTERM_UPDATE_SIGNING_KEY (fallback UPDATE_SIGNING_KEY) as unpadded base64url of
            the 32-byte Ed25519 seed (43 characters in the alphabet A-Z a-z 0-9 - _). The seed-
            derived public key must equal the embedded release public key; there is no key
            override, and the seed is never printed.
  verify    Verifies the 64-byte signature over the exact manifest bytes with the embedded
            release public key. Exit 0 when valid, 1 when invalid (or unreadable input).
  manifest  Convenience: writes SHA256SUMS.txt (LF lines "<64 lowercase hex>  <basename>") for
            the given asset files in argument order. If <out_dir_or_manifest> is an existing
            directory or ends with a path separator, writes <dir>/SHA256SUMS.txt; otherwise it
            names the manifest file itself and is overwritten.

Exit codes: 0 success, 1 failure (including verify mismatch), 2 usage error.
Requires Python 3 and the `cryptography` package. No network access.
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
import sys
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
UPDATER_BLOOD = REPO_ROOT / "src" / "updater" / "updater.blood"

# Pinned copy of RELEASE_SIGNING_PUBKEY_HEX (src/updater/updater.blood); the two must agree.
# Public key only: the private seed is never stored in the repository.
EMBEDDED_RELEASE_PUBKEY_HEX = "fb339d19fbad297339624e654d4126921ba8ae0e5862e906b2730ee52ef87f3d"

SEED_ENV_PRIMARY = "BLOODTERM_UPDATE_SIGNING_KEY"
SEED_ENV_FALLBACK = "UPDATE_SIGNING_KEY"
SIGNATURE_BYTES = 64
SEED_BYTES = 32
SEED_TEXT_LEN = 43

USAGE = """Usage:
  BLOODTERM_UPDATE_SIGNING_KEY=<43-char unpadded base64url Ed25519 seed> \\
    python scripts/sign-release.py sign <SHA256SUMS.txt> [<SHA256SUMS.txt.sig>]
  python scripts/sign-release.py verify <SHA256SUMS.txt> [<SHA256SUMS.txt.sig>]
  python scripts/sign-release.py manifest <out_dir_or_manifest> <asset> [<asset>...]
  python scripts/sign-release.py --help

sign      Writes 64 raw Ed25519 signature bytes over the exact manifest bytes (default output:
          <SHA256SUMS.txt>.sig). The seed comes from env BLOODTERM_UPDATE_SIGNING_KEY, falling
          back to UPDATE_SIGNING_KEY; it must derive the embedded BloodTerm release public key.
verify    Verifies <SHA256SUMS.txt>.sig with the embedded release public key; exit 0/1.
manifest  Writes SHA256SUMS.txt (LF lines "<64 lowercase hex>  <basename>") for the assets."""
SIGNING_KEY_NOTE = f"""Signing key:
  Set {SEED_ENV_PRIMARY} (fallback {SEED_ENV_FALLBACK}) to the unpadded base64url encoding of
  the 32-byte Ed25519 release seed (43 characters). The seed must derive the BloodTerm release
  public key embedded in src/updater/updater.blood (RELEASE_SIGNING_PUBKEY_HEX)."""


def fail(message: str) -> None:
    print(f"sign-release: {message}", file=sys.stderr)
    raise SystemExit(1)


def usage_error(message: str) -> None:
    print(f"sign-release: {message}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    raise SystemExit(2)


def print_help() -> None:
    print(USAGE)
    print()
    print(SIGNING_KEY_NOTE)


def expected_release_pubkey_hex() -> str:
    """Embedded release public key, cross-checked against src/updater/updater.blood.

    There is deliberately no environment or argument override: the expected key is always the
    pinned EMBEDDED_RELEASE_PUBKEY_HEX constant and the source in the checkout must agree with it.
    """
    if not UPDATER_BLOOD.is_file():
        fail(
            f"embedded key source not found: {UPDATER_BLOOD}; "
            "run from a BloodTerm repository checkout"
        )
    source = UPDATER_BLOOD.read_text(encoding="utf-8")
    match = re.search(
        r'\bRELEASE_SIGNING_PUBKEY_HEX\s*:\s*str\s*=\s*"([0-9a-f]{64})"', source
    )
    if not match:
        fail(f"could not read RELEASE_SIGNING_PUBKEY_HEX from {UPDATER_BLOOD}")
    hex_value = match.group(1)
    if hex_value != EMBEDDED_RELEASE_PUBKEY_HEX:
        fail(
            f"RELEASE_SIGNING_PUBKEY_HEX in {UPDATER_BLOOD} is {hex_value}, but "
            f"scripts/sign-release.py expects {EMBEDDED_RELEASE_PUBKEY_HEX}; "
            "update the signing script when rotating the release key"
        )
    return hex_value


def parse_seed_base64url(raw: str | None) -> str:
    """Strict unpadded base64url of exactly 32 bytes (43 characters). Never echoes the seed."""
    if raw is None:
        fail(
            f"signing key is not set (set {SEED_ENV_PRIMARY} or {SEED_ENV_FALLBACK} to the "
            "unpadded base64url 32-byte Ed25519 seed)"
        )
    text = raw.strip()
    if not text:
        fail("signing key environment variable is empty")
    if "=" in text:
        fail('signing key must be unpadded base64url (remove "=" padding)')
    if not re.fullmatch(r"[A-Za-z0-9_-]{%d}" % SEED_TEXT_LEN, text):
        fail(
            "signing key must be a 43-character unpadded base64url string "
            "(32-byte Ed25519 seed)"
        )
    try:
        seed = base64.urlsafe_b64decode(text + "=")
    except Exception:
        fail("signing key is not valid base64url")
    if len(seed) != SEED_BYTES:
        fail("signing key did not decode to 32 bytes")
    canonical = base64.urlsafe_b64encode(seed).decode("ascii").rstrip("=")
    if canonical != text:
        fail(
            "signing key is not canonical unpadded base64url "
            "(unused trailing bits must be zero)"
        )
    return text


def read_bytes_file(path_text: str, what: str, *, allow_empty: bool) -> bytes:
    path = Path(path_text)
    if not path.is_file():
        fail(f"{what} not found: {path_text}")
    try:
        data = path.read_bytes()
    except OSError as error:
        fail(f"could not read {what} {path_text}: {type(error).__name__}")
    if not data and not allow_empty:
        fail(f"{what} is empty: {path_text}")
    return data


def default_sig_path(manifest_arg: str) -> Path:
    return Path(manifest_arg + ".sig")


def cmd_manifest(args: list[str]) -> int:
    if len(args) < 2:
        usage_error("manifest needs <out_dir_or_manifest> and at least one asset file")
    target_arg = args[0]
    looks_like_dir = (
        Path(target_arg).is_dir()
        or target_arg.endswith("/")
        or target_arg.endswith("\\")
        or target_arg in (".", "..")
    )
    out_path = Path(target_arg) / "SHA256SUMS.txt" if looks_like_dir else Path(target_arg)

    lines: list[bytes] = []
    seen: set[str] = set()
    for asset_arg in args[1:]:
        asset = Path(asset_arg)
        if asset.is_dir():
            fail(f"asset is a directory, not a file: {asset_arg}")
        if not asset.is_file():
            fail(f"asset not found: {asset_arg}")
        name = asset.name
        if not name or name in (".", ".."):
            fail(f"asset has no usable file name: {asset_arg}")
        if name in seen:
            fail(f"duplicate asset file name: {name}")
        seen.add(name)
        digest = hashlib.sha256()
        try:
            with asset.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(chunk)
        except OSError as error:
            fail(f"could not read asset {asset_arg}: {type(error).__name__}")
        lines.append(f"{digest.hexdigest()}  {name}\n".encode("utf-8"))

    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        # Binary write keeps LF line endings on every platform.
        out_path.write_bytes(b"".join(lines))
    except OSError as error:
        fail(f"could not write manifest {out_path}: {type(error).__name__}")
    print(f"Wrote {out_path} ({sum(len(line) for line in lines)} bytes, {len(lines)} entries)")
    for line in lines:
        sys.stdout.write("  " + line.decode("utf-8"))
    return 0


def cmd_sign(args: list[str]) -> int:
    if len(args) == 0 or len(args) > 2:
        usage_error("sign needs <SHA256SUMS.txt> [<SHA256SUMS.txt.sig>]")
    manifest_arg = args[0]
    sig_path = Path(args[1]) if len(args) == 2 else default_sig_path(manifest_arg)
    message = read_bytes_file(manifest_arg, "checksums file", allow_empty=False)
    if Path(manifest_arg).resolve() == sig_path.resolve():
        fail("signature path must differ from the checksums file path")

    expected_hex = expected_release_pubkey_hex()

    raw_seed = os.environ.get(SEED_ENV_PRIMARY)
    if raw_seed is None or not raw_seed.strip():
        raw_seed = os.environ.get(SEED_ENV_FALLBACK)
    seed_text = parse_seed_base64url(raw_seed)
    seed = base64.urlsafe_b64decode(seed_text + "=")

    try:
        private_key = Ed25519PrivateKey.from_private_bytes(seed)
    except Exception as error:
        # Never echo key material or raw library messages that could include it.
        fail(f"signing key could not be imported as an Ed25519 key ({type(error).__name__})")
    public_key = private_key.public_key()
    pubkey_hex = public_key.public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    ).hex()
    del seed
    if pubkey_hex != expected_hex:
        fail(
            "signing key does not derive the embedded BloodTerm release public key; "
            "refusing to sign with an unexpected key"
        )

    try:
        signature = private_key.sign(message)
    except Exception as error:
        fail(f"signing failed ({type(error).__name__})")
    if len(signature) != SIGNATURE_BYTES:
        fail(f"unexpected Ed25519 signature length: {len(signature)}")
    try:
        public_key.verify(signature, message)
    except Exception:
        fail("signature self-check failed")

    try:
        sig_path.write_bytes(signature)
    except OSError as error:
        fail(f"could not write signature {sig_path}: {type(error).__name__}")
    sig_arg = args[1] if len(args) == 2 else f"{manifest_arg}.sig"
    print(
        f"Signed {manifest_arg} ({len(message)} bytes) -> {sig_arg} "
        f"({len(signature)} bytes, raw Ed25519)"
    )
    print(f"Release public key: {pubkey_hex} (matches embedded key in {UPDATER_BLOOD.relative_to(REPO_ROOT)})")
    return 0


def cmd_verify(args: list[str]) -> int:
    if len(args) == 0 or len(args) > 2:
        usage_error("verify needs <SHA256SUMS.txt> [<SHA256SUMS.txt.sig>]")
    manifest_arg = args[0]
    sig_path = Path(args[1]) if len(args) == 2 else default_sig_path(manifest_arg)
    message = read_bytes_file(manifest_arg, "checksums file", allow_empty=False)
    sig_arg = args[1] if len(args) == 2 else f"{manifest_arg}.sig"
    signature = read_bytes_file(sig_arg, "signature file", allow_empty=True)
    if len(signature) != SIGNATURE_BYTES:
        fail(
            f"signature must be exactly {SIGNATURE_BYTES} raw Ed25519 bytes, got {len(signature)}"
        )
    expected_hex = expected_release_pubkey_hex()
    public_key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(expected_hex))
    try:
        public_key.verify(signature, message)
    except InvalidSignature:
        fail(
            f"signature verification FAILED for {manifest_arg} ({len(message)} bytes) "
            f"with release public key {expected_hex}"
        )
    print(f"Verified {manifest_arg} ({len(message)} bytes) with release public key {expected_hex}")
    return 0


def main(argv: list[str]) -> int:
    if not argv:
        usage_error("missing mode")
    mode = argv[0]
    rest = argv[1:]
    if mode in ("-h", "--help", "help"):
        print_help()
        return 0
    if mode == "sign":
        return cmd_sign(rest)
    if mode == "verify":
        return cmd_verify(rest)
    if mode == "manifest":
        return cmd_manifest(rest)
    usage_error(f"unknown mode: {mode}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
