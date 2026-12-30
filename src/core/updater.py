"""
Over-The-Air (OTA) Cryptographically Verified Auto-Updater for KaioScale.

Security & Integrity Model:
  - Remote manifest (`latest.json` on GitHub Releases or custom HTTPS URL) MUST carry an
    Ed25519 signature created with the maintainer's offline private key (`ota_ed25519_private.pem`).
  - KaioScale.exe embeds only `assets/ota_public_key.pem`.
  - Any downloaded installer or delta patch ZIP is verified against BOTH:
      1) Ed25519 signature over canonical metadata + SHA-256 checksums + byte sizes
      2) Exact SHA-256 digest and byte length of the downloaded file on disk
  - Self-update on Windows detaches a lightweight PowerShell runner that waits cleanly
    for current KaioScale.exe PID exit, applies `KaioScale_Setup.exe` (`/VERYSILENT /TASKS=""`)
    or extracts delta patch files, preserves user settings/cache/presets, and relaunches KaioScale.exe.
"""
import json
import base64
import hashlib
import os
import shlex
import ssl
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from PySide6.QtCore import QThread, Signal

from .config import (
    get_app_root,
    get_assets_dir,
    get_logs_dir,
    get_macos_app_bundle,
    get_updates_dir,
    _is_writable_dir,
    is_compiled_app,
)
from .proc_launcher import spawn_detached_powershell, spawn_detached_shell_script
from .version import APP_VERSION, get_ota_manifest_url, is_ota_configured, is_newer_version


def _build_ssl_context() -> ssl.SSLContext:
    """
    Build a verified TLS context that always works inside frozen macOS `.app` bundles
    (where Python.org OpenSSL lacks system CA paths unless `certifi` or `/etc/ssl/cert.pem` is loaded).
    """
    try:
        import certifi
        ca_bundle = certifi.where()
        if ca_bundle and os.path.isfile(ca_bundle):
            return ssl.create_default_context(cafile=ca_bundle)
    except Exception:
        pass
    for fallback_ca in ("/etc/ssl/cert.pem", "/private/etc/ssl/cert.pem"):
        if os.path.isfile(fallback_ca):
            try:
                return ssl.create_default_context(cafile=fallback_ca)
            except Exception:
                pass
    return ssl.create_default_context()


def _validate_ota_url(url: str) -> None:
    parsed = urllib.parse.urlparse(str(url).strip())
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower()
    if scheme == "https" and host:
        return
    if scheme == "http" and host in ("127.0.0.1", "localhost"):
        return
    raise ValueError(f"URL OTA non sicuro o schema non consentito: {url!r}")


def build_signing_payload(manifest: dict) -> bytes:
    """Canonical byte string signed by Ed25519 private key and verified by all clients."""
    setup = manifest.get("setup") or {}
    patch = manifest.get("patch") or {}
    msg = (
        f"{manifest.get('version', '')}|"
        f"{setup.get('filename', '')}|{setup.get('sha256', '')}|{int(setup.get('size', 0) or 0)}|"
        f"{patch.get('filename', '')}|{patch.get('sha256', '')}|{int(patch.get('size', 0) or 0)}"
    )
    return msg.encode("utf-8")


def load_public_key(pub_pem_bytes: bytes | None = None) -> Ed25519PublicKey:
    if pub_pem_bytes is None:
        pem_path = get_assets_dir() / "ota_public_key.pem"
        if not pem_path.exists():
            raise FileNotFoundError(f"Chiave pubblica OTA mancante: {pem_path}")
        pub_pem_bytes = pem_path.read_bytes()
    pub = serialization.load_pem_public_key(pub_pem_bytes)
    if not isinstance(pub, Ed25519PublicKey):
        raise ValueError("La chiave pubblica OTA non è Ed25519.")
    return pub


def verify_manifest_signature(manifest: dict, pub_pem_bytes: bytes | None = None) -> bool:
    """Verify Ed25519 signature embedded in remote latest.json manifest."""
    sig_b64 = manifest.get("signature_ed25519", "")
    if not sig_b64:
        return False
    try:
        sig = base64.b64decode(sig_b64.encode("ascii"))
        pub = load_public_key(pub_pem_bytes)
        pub.verify(sig, build_signing_payload(manifest))
        return True
    except Exception:
        return False


def fetch_update_manifest(manifest_url: str | None = None, timeout_s: float = 8.0, pub_pem_bytes: bytes | None = None) -> dict:
    """
    Download and verify update manifest JSON.
    Returns dict with keys: ok, update_available, current_version, remote_version, manifest, error.
    """
    url = manifest_url or get_ota_manifest_url()
    if not manifest_url and not is_ota_configured():
        return {
            "ok": False,
            "not_configured": True,
            "current_version": APP_VERSION,
            "update_available": False,
            "error": "Repository OTA GitHub Releases non ancora configurato.",
        }

    try:
        _validate_ota_url(url)
        req = urllib.request.Request(url, headers={"User-Agent": f"KaioScale/{APP_VERSION}"})
        ssl_ctx = _build_ssl_context() if url.lower().startswith("https://") else None
        with urllib.request.urlopen(req, timeout=timeout_s, context=ssl_ctx) as resp:
            raw_bytes = resp.read(1_048_576 + 1)
            if len(raw_bytes) > 1_048_576:
                raise ValueError("Manifest OTA supera il limite di sicurezza (1 MB).")
            raw = raw_bytes.decode("utf-8")
        manifest = json.loads(raw)
    except Exception as e:
        return {
            "ok": False,
            "current_version": APP_VERSION,
            "update_available": False,
            "error": str(e),
        }

    if not verify_manifest_signature(manifest, pub_pem_bytes=pub_pem_bytes):
        return {
            "ok": False,
            "current_version": APP_VERSION,
            "update_available": False,
            "error": "Firma crittografica Ed25519 del manifest non valida o manomessa.",
        }

    remote_ver = str(manifest.get("version", "0.0.0"))
    return {
        "ok": True,
        "current_version": APP_VERSION,
        "remote_version": remote_ver,
        "update_available": is_newer_version(remote_ver, APP_VERSION),
        "manifest": manifest,
    }


def select_best_package(manifest: dict) -> tuple[str, dict]:
    """
    Select the best verified OTA artifact for the active OS:
      - macOS: prefer `macos_zip` (`patch` containing updated `KaioScale.app`) when the `.app` parent dir is writable,
        otherwise `macos_dmg` (`setup` / `.dmg` installer).
      - Windows: prefer compact `delta_zip` when install dir is user-writable, else `setup_exe`.
    """
    app_dir = get_app_root()
    frozen = is_compiled_app()
    patch = manifest.get("patch") or {}
    setup = manifest.get("setup") or manifest.get("dmg") or {}

    if sys.platform == "darwin":
        bundle = get_macos_app_bundle()
        target_parent = bundle.parent if bundle is not None else app_dir
        can_zip = bool(
            patch.get("url")
            and patch.get("sha256")
            and _is_writable_dir(target_parent)
        )
        if can_zip:
            return "macos_zip", patch
        if setup.get("url") and setup.get("sha256"):
            return "macos_dmg", setup
        if patch.get("url") and patch.get("sha256"):
            return "macos_zip", patch
        raise ValueError("Nessun pacchetto OTA macOS valido presente nel manifest.")

    can_patch = bool(
        frozen
        and patch.get("url")
        and patch.get("sha256")
        and _is_writable_dir(app_dir)
    )
    if can_patch:
        return "delta_zip", patch
    if setup.get("url") and setup.get("sha256"):
        return "setup_exe", setup
    if patch.get("url") and patch.get("sha256"):
        return "delta_zip", patch
    raise ValueError("Nessun pacchetto OTA valido presente nel manifest.")


def download_and_verify_package(pkg_info: dict, dest_dir: Path | None = None, progress_cb=None, cancel_check=None) -> Path:
    """Stream package from HTTPS URL, verify byte count and SHA-256 digest before returning Path."""
    url = str(pkg_info["url"])
    _validate_ota_url(url)
    expected_sha = str(pkg_info["sha256"]).lower().strip()
    expected_size = int(pkg_info.get("size", 0) or 0)
    filename = str(pkg_info.get("filename") or "KaioScale_Update.bin")
    if Path(filename).name != filename or "/" in filename or "\\" in filename or ".." in filename:
        raise ValueError(f"Nome file pacchetto OTA non valido: {filename!r}")

    out_dir = dest_dir or get_updates_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = out_dir / f"{filename}.part"
    final_path = out_dir / filename

    req = urllib.request.Request(url, headers={"User-Agent": f"KaioScale/{APP_VERSION}"})
    ssl_ctx = _build_ssl_context() if url.lower().startswith("https://") else None
    hasher = hashlib.sha256()
    received = 0
    max_allowed = expected_size if expected_size > 0 else (750 * 1024 * 1024)

    with urllib.request.urlopen(req, timeout=30.0, context=ssl_ctx) as resp:
        total = expected_size or int(resp.headers.get("Content-Length") or 0)
        with open(tmp_path, "wb") as f:
            while True:
                if cancel_check and cancel_check():
                    raise InterruptedError("Download annullato dall'utente.")
                chunk = resp.read(65536)
                if not chunk:
                    break
                received += len(chunk)
                if received > max_allowed:
                    raise ValueError(f"Pacchetto OTA eccede la dimensione attesa ({received} > {max_allowed} byte).")
                f.write(chunk)
                hasher.update(chunk)
                if progress_cb and total > 0:
                    progress_cb(min(99, int(100 * received / total)), received, total)

    actual_sha = hasher.hexdigest().lower()
    if actual_sha != expected_sha:
        tmp_path.unlink(missing_ok=True)
        raise ValueError(f"Checksum SHA-256 non valido! Atteso {expected_sha[:12]}, ottenuto {actual_sha[:12]}.")
    if expected_size and received != expected_size:
        tmp_path.unlink(missing_ok=True)
        raise ValueError(f"Dimensione pacchetto errata ({received} vs {expected_size} byte).")

    if final_path.exists():
        final_path.unlink(missing_ok=True)
    tmp_path.replace(final_path)
    if progress_cb:
        progress_cb(100, received, expected_size or received)
    return final_path


def _ps_single_quote(value: str) -> str:
    return value.replace("'", "''")


def build_macos_apply_update_script(
    pkg_type: str,
    pkg_path: Path,
    app_bundle: Path,
    wait_pid: int,
    relaunch_target: Path | None = None,
    log_path: Path | None = None,
) -> Path:
    """
    Generate a resilient macOS POSIX shell self-updater script (`apply_ota_update.sh`) that:
      1) Waits cleanly for `wait_pid` exit (and forces termination if hung > 8s)
      2) Applies verified `.zip` (`ditto -xk`) or `.dmg` (`hdiutil attach`) by swapping `KaioScale.app` atomically
         (rotating existing bundle to `.old` before moving the updated bundle into place)
      3) Strips `com.apple.quarantine` and relaunches visibly via `open -n` (or direct executable for tests)
    """
    sh_path = pkg_path.parent / "apply_ota_update.sh"
    if log_path is None:
        log_path = get_logs_dir() / "ota_apply.log"
    launch_p = Path(relaunch_target or app_bundle)

    q_pkg = shlex.quote(str(pkg_path))
    q_app = shlex.quote(str(app_bundle))
    q_launch = shlex.quote(str(launch_p))
    q_log = shlex.quote(str(log_path))

    if pkg_type == "macos_dmg":
        extract_block = """
MNT_DIR="$STAGE_DIR/mnt"
mkdir -p "$MNT_DIR"
log_ota "Mounting verified DMG: $PKG_PATH"
hdiutil attach "$PKG_PATH" -mountpoint "$MNT_DIR" -nobrowse -quiet
NEW_APP="$(find "$MNT_DIR" -maxdepth 2 -name "*.app" -type d | head -n 1)"
if [ -z "$NEW_APP" ]; then
    hdiutil detach "$MNT_DIR" -quiet || true
    log_ota "ERROR: No .app bundle found inside DMG"
    exit 2
fi
log_ota "Copying updated bundle from DMG: $NEW_APP"
ditto "$NEW_APP" "$STAGE_DIR/KaioScale.app"
hdiutil detach "$MNT_DIR" -quiet || true
SRC_APP="$STAGE_DIR/KaioScale.app"
"""
    else:
        extract_block = """
log_ota "Extracting verified macOS patch ZIP: $PKG_PATH"
if command -v ditto >/dev/null 2>&1; then
    ditto -xk "$PKG_PATH" "$STAGE_DIR"
else
    unzip -qo "$PKG_PATH" -d "$STAGE_DIR"
fi
SRC_APP="$(find "$STAGE_DIR" -maxdepth 2 -name "*.app" -type d | head -n 1)"
"""

    sh_body = f"""#!/bin/bash
set -euo pipefail

PKG_PATH={q_pkg}
APP_BUNDLE={q_app}
LAUNCH_TARGET={q_launch}
LOG_FILE={q_log}
WAIT_PID={int(wait_pid)}
STAGE_DIR="$(dirname "$PKG_PATH")/_ota_stage_macos"

log_ota() {{
    mkdir -p "$(dirname "$LOG_FILE")" 2>/dev/null || true
    printf '%s | %s\\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" >> "$LOG_FILE"
}}

log_ota "macOS OTA updater started: pkg_type={pkg_type}, wait_pid=$WAIT_PID, app_bundle=$APP_BUNDLE"

for _ in $(seq 1 32); do
    if ! kill -0 "$WAIT_PID" 2>/dev/null; then
        break
    fi
    sleep 0.25
done
if kill -0 "$WAIT_PID" 2>/dev/null; then
    log_ota "Parent PID $WAIT_PID still alive after 8s; sending SIGKILL."
    kill -9 "$WAIT_PID" 2>/dev/null || true
    sleep 0.4
fi
sleep 0.35

rm -rf "$STAGE_DIR"
mkdir -p "$STAGE_DIR"
{extract_block}

if [ -n "${{SRC_APP:-}}" ] && [ -d "$SRC_APP" ]; then
    OLD_BUNDLE="${{APP_BUNDLE}}.old"
    rm -rf "$OLD_BUNDLE" 2>/dev/null || true
    HAD_OLD=0
    if [ -d "$APP_BUNDLE" ]; then
        mv "$APP_BUNDLE" "$OLD_BUNDLE"
        HAD_OLD=1
    fi
    mkdir -p "$(dirname "$APP_BUNDLE")"
    if ! mv "$SRC_APP" "$APP_BUNDLE" || [ ! -d "$APP_BUNDLE/Contents" ]; then
        log_ota "ERROR swapping macOS bundle; initiating automatic rollback..."
        rm -rf "$APP_BUNDLE" 2>/dev/null || true
        if [ "$HAD_OLD" -eq 1 ] && [ -d "$OLD_BUNDLE" ]; then
            mv "$OLD_BUNDLE" "$APP_BUNDLE"
            log_ota "ROLLBACK COMPLETED: previous KaioScale.app restored."
        fi
        exit 3
    fi
    rm -rf "$OLD_BUNDLE" 2>/dev/null || true
    xattr -dr com.apple.quarantine "$APP_BUNDLE" 2>/dev/null || true
    touch "$APP_BUNDLE" 2>/dev/null || true
    log_ota "Updated macOS app bundle installed cleanly at: $APP_BUNDLE"
else
    # Flat directory delta payload fallback (used in tests or non-bundle directories)
    mkdir -p "$APP_BUNDLE"
    cp -R "$STAGE_DIR"/. "$APP_BUNDLE"/
    log_ota "Updated flat payload copied cleanly into: $APP_BUNDLE"
fi

rm -rf "$STAGE_DIR" 2>/dev/null || true

if [ -e "$LAUNCH_TARGET" ]; then
    log_ota "Relaunching updated application: $LAUNCH_TARGET"
    if [ "${{LAUNCH_TARGET##*.}}" = "app" ] && command -v open >/dev/null 2>&1; then
        open -n "$LAUNCH_TARGET" || "$LAUNCH_TARGET/Contents/MacOS/KaioScale" >/dev/null 2>&1 &
    elif [ -x "$LAUNCH_TARGET" ]; then
        "$LAUNCH_TARGET" >/dev/null 2>&1 &
    else
        /bin/bash "$LAUNCH_TARGET" >/dev/null 2>&1 &
    fi
    log_ota "OTA update finished cleanly."
else
    log_ota "ERROR: relaunch target not found at $LAUNCH_TARGET"
    exit 2
fi
"""
    sh_path.write_text(sh_body, encoding="utf-8", newline="\n")
    try:
        os.chmod(sh_path, 0o755)
    except Exception:
        pass
    return sh_path


def build_apply_update_script(
    pkg_type: str,
    pkg_path: Path,
    install_dir: Path,
    wait_pid: int,
    relaunch_exe: Path | None = None,
    log_path: Path | None = None,
) -> Path:
    """
    Generate a resilient OS-native self-updater script:
      - macOS (`macos_zip` / `macos_dmg` or darwin): POSIX bash `apply_ota_update.sh`
      - Windows (`setup_exe` / `delta_zip`): PowerShell `apply_ota_update.ps1`
    """
    if pkg_type in ("macos_zip", "macos_dmg") or (sys.platform == "darwin" and pkg_type not in ("setup_exe", "delta_zip")):
        return build_macos_apply_update_script(
            pkg_type=pkg_type if pkg_type.startswith("macos_") else "macos_zip",
            pkg_path=pkg_path,
            app_bundle=install_dir,
            wait_pid=wait_pid,
            relaunch_target=relaunch_exe,
            log_path=log_path,
        )
    ps_path = pkg_path.parent / "apply_ota_update.ps1"
    exe_to_start = Path(relaunch_exe or (install_dir / "KaioScale.exe"))
    if log_path is None:
        log_path = get_logs_dir() / "ota_apply.log"

    pkg_sq = _ps_single_quote(str(pkg_path))
    dir_sq = _ps_single_quote(str(install_dir))
    exe_sq = _ps_single_quote(str(exe_to_start))
    log_sq = _ps_single_quote(str(log_path))

    if pkg_type == "setup_exe":
        apply_block = f"""
    $innoArgs = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /FORCECLOSEAPPLICATIONS /DIR="' + $installDir + '" /TASKS=""'
    Write-OtaLog ("Running installer: " + $pkgPath + " " + $innoArgs)
    $procSetup = Start-Process -FilePath $pkgPath -ArgumentList $innoArgs -Wait -PassThru
    Write-OtaLog ("Installer ExitCode=" + $procSetup.ExitCode)
    if ($procSetup.ExitCode -ne 0) {{
        throw ("Installer returned non-zero exit code: " + $procSetup.ExitCode)
    }}
"""
    else:
        apply_block = f"""
    $stageDir = Join-Path (Split-Path -Path $pkgPath -Parent) "_ota_stage"
    $backupDir = Join-Path (Split-Path -Path $pkgPath -Parent) "_ota_backup"
    if (Test-Path -LiteralPath $stageDir) {{
        Remove-Item -LiteralPath $stageDir -Recurse -Force -ErrorAction SilentlyContinue
    }}
    if (Test-Path -LiteralPath $backupDir) {{
        Remove-Item -LiteralPath $backupDir -Recurse -Force -ErrorAction SilentlyContinue
    }}
    New-Item -ItemType Directory -Path $stageDir -Force | Out-Null
    New-Item -ItemType Directory -Path $backupDir -Force | Out-Null

    Write-OtaLog ("Expanding delta patch into stage dir: " + $stageDir)
    Expand-Archive -LiteralPath $pkgPath -DestinationPath $stageDir -Force

    # Wait for executable lock release and rotate existing EXE to .old if needed
    $oldExe = $exeToStart + ".old"
    $rotated = $false
    if (Test-Path -LiteralPath $oldExe) {{
        Remove-Item -LiteralPath $oldExe -Force -ErrorAction SilentlyContinue
    }}
    if (Test-Path -LiteralPath $exeToStart) {{
        for ($r = 0; $r -lt 25; $r++) {{
            try {{
                Move-Item -LiteralPath $exeToStart -Destination $oldExe -Force -ErrorAction Stop
                $rotated = $true
                break
            }} catch {{
                Start-Sleep -Milliseconds 250
            }}
        }}
        Write-OtaLog ("Target EXE lock check/rotate completed: rotated=" + $rotated)
    }}

    $files = Get-ChildItem -LiteralPath $stageDir -Recurse -File
    Write-OtaLog ("Copying " + $files.Count + " updated files into " + $installDir)
    try {{
        foreach ($f in $files) {{
            $rel = $f.FullName.Substring($stageDir.Length).TrimStart('\\', '/')
            $dst = Join-Path $installDir $rel
            $dstDir = Split-Path -Path $dst -Parent
            if (-not (Test-Path -LiteralPath $dstDir)) {{
                [System.IO.Directory]::CreateDirectory($dstDir) | Out-Null
            }}
            if (Test-Path -LiteralPath $dst) {{
                $bakDst = Join-Path $backupDir $rel
                $bakDir = Split-Path -Path $bakDst -Parent
                if (-not (Test-Path -LiteralPath $bakDir)) {{
                    [System.IO.Directory]::CreateDirectory($bakDir) | Out-Null
                }}
                [System.IO.File]::Copy($dst, $bakDst, $true)
            }}
            $copied = $false
            $lastErr = $null
            for ($try = 0; $try -lt 12; $try++) {{
                try {{
                    [System.IO.File]::Copy($f.FullName, $dst, $true)
                    $copied = $true
                    break
                }} catch {{
                    $lastErr = $_
                    Start-Sleep -Milliseconds 250
                }}
            }}
            if (-not $copied) {{
                throw ("Failed copying " + $rel + ": " + $lastErr)
            }}
        }}
    }} catch {{
        $copyErr = $_.Exception.Message
        Write-OtaLog ("ERROR during patch copy (" + $copyErr + "); initiating automatic rollback...")
        if (Test-Path -LiteralPath $backupDir) {{
            foreach ($bf in (Get-ChildItem -LiteralPath $backupDir -Recurse -File -ErrorAction SilentlyContinue)) {{
                $brel = $bf.FullName.Substring($backupDir.Length).TrimStart('\\', '/')
                $bdst = Join-Path $installDir $brel
                try {{ [System.IO.File]::Copy($bf.FullName, $bdst, $true) }} catch {{}}
            }}
        }}
        if ($rotated -and (Test-Path -LiteralPath $oldExe)) {{
            try {{ Move-Item -LiteralPath $oldExe -Destination $exeToStart -Force -ErrorAction Stop }} catch {{}}
        }}
        Write-OtaLog "ROLLBACK COMPLETED: previous version restored."
        throw $copyErr
    }}
    Remove-Item -LiteralPath $stageDir -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $backupDir -Recurse -Force -ErrorAction SilentlyContinue
"""

    ps_body = f"""$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$pkgPath = '{pkg_sq}'
$installDir = '{dir_sq}'
$exeToStart = '{exe_sq}'
$logFile = '{log_sq}'
$waitPid = {int(wait_pid)}

function Write-OtaLog([string]$msg) {{
    try {{
        $logParent = Split-Path -Path $logFile -Parent
        if ($logParent -and -not (Test-Path -LiteralPath $logParent)) {{
            [System.IO.Directory]::CreateDirectory($logParent) | Out-Null
        }}
        $line = (Get-Date -Format "yyyy-MM-dd HH:mm:ss.fff") + " | " + $msg + [Environment]::NewLine
        [System.IO.File]::AppendAllText($logFile, $line, [System.Text.Encoding]::UTF8)
    }} catch {{}}
}}

Write-OtaLog ("OTA updater started: pkg_type={pkg_type}, wait_pid=" + $waitPid + ", install_dir=" + $installDir)

try {{
    for ($i = 0; $i -lt 32; $i++) {{
        $proc = Get-Process -Id $waitPid -ErrorAction SilentlyContinue
        if (-not $proc) {{ break }}
        Start-Sleep -Milliseconds 250
    }}
    $stillRunning = Get-Process -Id $waitPid -ErrorAction SilentlyContinue
    if ($stillRunning) {{
        Write-OtaLog ("Parent PID " + $waitPid + " still alive after 8s; terminating cleanly to release locks.")
        Stop-Process -Id $waitPid -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 600
    }}
    Start-Sleep -Milliseconds 400
{apply_block}
    $launchTarget = $exeToStart
    if (-not (Test-Path -LiteralPath $launchTarget)) {{
        $fallbackExe = Join-Path $installDir "KaioScale.exe"
        if (Test-Path -LiteralPath $fallbackExe) {{
            $launchTarget = $fallbackExe
        }}
    }}
    if (Test-Path -LiteralPath $launchTarget) {{
        Start-Sleep -Milliseconds 450
        Write-OtaLog ("Relaunching updated application: " + $launchTarget)
        $restarted = $false
        try {{
            $pNew = Start-Process -FilePath $launchTarget -WorkingDirectory $installDir -WindowStyle Normal -PassThru
            if ($pNew) {{
                $restarted = $true
                Write-OtaLog ("Relaunch started PID=" + $pNew.Id)
            }}
        }} catch {{
            Write-OtaLog ("Start-Process relaunch warning: " + $_.Exception.Message)
        }}
        if (-not $restarted -and $launchTarget.ToLower().EndsWith(".exe")) {{
            Write-OtaLog ("Fallback relaunch via explorer.exe: " + $launchTarget)
            Start-Process -FilePath "explorer.exe" -ArgumentList @($launchTarget)
        }}
        Write-OtaLog "OTA update finished cleanly."
    }} else {{
        Write-OtaLog ("ERROR: relaunch executable not found at " + $launchTarget)
        exit 2
    }}
}} catch {{
    Write-OtaLog ("FATAL OTA ERROR: " + $_.Exception.Message)
    exit 1
}}
"""
    ps_path.write_text(ps_body, encoding="utf-8")
    return ps_path


def launch_detached_updater(script_path: Path) -> None:
    """Spawn OS-native detached updater cleanly via centralized process launcher."""
    if script_path.suffix == ".sh" or sys.platform == "darwin":
        spawn_detached_shell_script(script_path)
    else:
        spawn_detached_powershell(script_path)


class UpdateCheckWorker(QThread):
    checked = Signal(dict)

    def __init__(self, manifest_url: str | None = None, silent: bool = False):
        super().__init__()
        self.manifest_url = manifest_url
        self.silent = silent

    def run(self):
        res = fetch_update_manifest(self.manifest_url)
        res["silent"] = self.silent
        self.checked.emit(res)


class UpdateDownloadWorker(QThread):
    progress = Signal(int, int, int)
    completed = Signal(dict)

    def __init__(self, manifest: dict):
        super().__init__()
        self.manifest = manifest
        self._cancel = False

    def request_cancel(self):
        self._cancel = True

    def run(self):
        try:
            pkg_type, pkg_info = select_best_package(self.manifest)
            path = download_and_verify_package(
                pkg_info,
                progress_cb=lambda pct, r, t: self.progress.emit(pct, r, t),
                cancel_check=lambda: self._cancel,
            )
            self.completed.emit({"ok": True, "pkg_type": pkg_type, "path": str(path)})
        except Exception as e:
            self.completed.emit({"ok": False, "error": str(e)})
