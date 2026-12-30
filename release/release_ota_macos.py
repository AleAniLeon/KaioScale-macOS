"""
KaioScale macOS Signed OTA Release Pipeline:
  1. Verifies version & repo in src/core/version.py
  2. Packages drag-to-Applications `KaioScale_macOS.dmg` via `hdiutil`
  3. Packages `KaioScale_macOS_Patch_vX.Y.Z.zip` via `ditto` (preserving symlinks & Mach-O signatures)
  4. Generates & signs canonical `latest.json` using Ed25519 private key (file or OTA_ED25519_PRIVATE_KEY_B64)
  5. Self-verifies Ed25519 signature against `assets/ota_public_key.pem`
  6. Publishes `latest.json`, `KaioScale_macOS.dmg`, and `KaioScale_macOS_Patch_vX.Y.Z.zip` to GitHub Releases when `--publish` is set.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from src.core.updater import build_signing_payload, verify_manifest_signature
from src.core.version import APP_RELEASE_NAME

DEFAULT_PRIV_KEY = Path.home() / ".kaioscale_signing" / "ota_ed25519_private.pem"


def sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest().lower(), size


def load_private_key(key_file: Path | None = None) -> Ed25519PrivateKey:
    b64_env = os.environ.get("OTA_ED25519_PRIVATE_KEY_B64", "").strip()
    if b64_env:
        pem_bytes = base64.b64decode(b64_env)
    else:
        kp = key_file or DEFAULT_PRIV_KEY
        if not kp.exists():
            raise FileNotFoundError(f"Chiave privata OTA Ed25519 non trovata: {kp}")
        pem_bytes = kp.read_bytes()
    sk = serialization.load_pem_private_key(pem_bytes, password=None)
    if not isinstance(sk, Ed25519PrivateKey):
        raise ValueError("La chiave di firma OTA deve essere Ed25519.")
    return sk


def sign_manifest(manifest: dict, key_file: Path | None = None) -> dict:
    sk = load_private_key(key_file)
    sig = sk.sign(build_signing_payload(manifest))
    out = dict(manifest)
    out["signature_ed25519"] = base64.b64encode(sig).decode("ascii")
    pub_bytes = (ROOT / "assets" / "ota_public_key.pem").read_bytes()
    if not verify_manifest_signature(out, pub_pem_bytes=pub_bytes):
        raise RuntimeError("Verifica firma Ed25519 sul manifest macOS fallita!")
    return out


def create_dmg(app_bundle: Path, out_dmg: Path, version: str) -> Path:
    stage = out_dmg.parent / "_dmg_stage"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ditto", str(app_bundle), str(stage / "KaioScale.app")], check=True)
    os.symlink("/Applications", str(stage / "Applications"))
    if out_dmg.exists():
        out_dmg.unlink()
    subprocess.run(
        [
            "hdiutil",
            "create",
            "-volname",
            f"KaioScale v{version}",
            "-srcfolder",
            str(stage),
            "-ov",
            "-format",
            "UDZO",
            str(out_dmg),
        ],
        check=True,
    )
    shutil.rmtree(stage, ignore_errors=True)
    return out_dmg


def create_patch_zip(app_bundle: Path, out_zip: Path) -> Path:
    if out_zip.exists():
        out_zip.unlink()
    subprocess.run(
        ["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(app_bundle), str(out_zip)],
        check=True,
    )
    return out_zip


def main():
    ap = argparse.ArgumentParser(description="KaioScale macOS Signed OTA Release Pipeline")
    ap.add_argument("--version", required=True)
    ap.add_argument("--repo", default="AleAniLeon/KaioScale-macOS")
    ap.add_argument("--app", default=str(ROOT / "dist_macos" / "KaioScale.app"))
    ap.add_argument("--notes", default="KaioScale per macOS — Release ufficiale.")
    ap.add_argument("--publish", action="store_true")
    args = ap.parse_args()

    # Keep version.py synced
    ver_file = ROOT / "src" / "core" / "version.py"
    vtxt = ver_file.read_text(encoding="utf-8")
    vtxt = re.sub(r'APP_VERSION\s*=\s*"[^"]+"', f'APP_VERSION = "{args.version}"', vtxt)
    vtxt = re.sub(r'OTA_GITHUB_REPO\s*=\s*"[^"]+"', f'OTA_GITHUB_REPO = "{args.repo}"', vtxt)
    ver_file.write_text(vtxt, encoding="utf-8")

    app_bundle = Path(args.app)
    if not app_bundle.exists():
        raise SystemExit(f"App bundle non trovato: {app_bundle}")

    stage = ROOT / "Output" / f"ota_macos_v{args.version}"
    stage.mkdir(parents=True, exist_ok=True)

    dmg_name = "KaioScale_macOS.dmg"
    patch_name = f"KaioScale_macOS_Patch_v{args.version}.zip"
    dmg_path = create_dmg(app_bundle, stage / dmg_name, args.version)
    patch_path = create_patch_zip(app_bundle, stage / patch_name)

    dmg_sha, dmg_sz = sha256_file(dmg_path)
    patch_sha, patch_sz = sha256_file(patch_path)

    tag = f"v{args.version}"
    dl_base = f"https://github.com/{args.repo}/releases/download/{tag}"

    manifest = {
        "app": "KaioScale",
        "release_name": APP_RELEASE_NAME,
        "platform": "macos",
        "version": args.version,
        "tag": tag,
        "released_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "notes_it": args.notes,
        "setup": {
            "filename": dmg_name,
            "url": f"{dl_base}/{dmg_name}",
            "sha256": dmg_sha,
            "size": dmg_sz,
        },
        "patch": {
            "filename": patch_name,
            "url": f"{dl_base}/{patch_name}",
            "sha256": patch_sha,
            "size": patch_sz,
        },
    }
    signed = sign_manifest(manifest)
    manifest_path = stage / "latest.json"
    manifest_path.write_text(json.dumps(signed, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[macOS OTA] Pacchetto firmato pronto in: {stage}")
    print(f"  DMG:   {dmg_name} ({dmg_sz / 1048576:.2f} MB) sha256={dmg_sha[:16]}...")
    print(f"  PATCH: {patch_name} ({patch_sz / 1048576:.2f} MB) sha256={patch_sha[:16]}...")

    if not args.publish:
        return

    gh = shutil.which("gh") or "gh"
    # Replace existing release if re-running same tag
    subprocess.run([gh, "release", "delete", tag, "--repo", args.repo, "--yes"], check=False)
    subprocess.run(
        [
            gh,
            "release",
            "create",
            tag,
            str(manifest_path),
            str(dmg_path),
            str(patch_path),
            "--repo",
            args.repo,
            "--title",
            f"{APP_RELEASE_NAME} macOS ({tag})",
            "--notes",
            args.notes,
            "--latest",
        ],
        check=True,
    )
    print(f"[macOS OTA] PUBBLICATO LIVE: https://github.com/{args.repo}/releases/tag/{tag}")


if __name__ == "__main__":
    main()
