"""
Native macOS Standalone `.app` Builder for KaioScale (Apple Silicon & Intel).
  1. Generates Retina `KaioScale.icns` from `assets/logo_light.png` via `sips` + `iconutil`
  2. Compiles standalone `dist/KaioScale.app` bundle via PyInstaller (`--onedir --windowed`)
  3. Injects macOS High-DPI / bundle metadata into `Info.plist`
  4. Ad-hoc codesigns `dist/KaioScale.app` for Apple Silicon execution
  5. Runs `--smoke-test` on the compiled binary in an isolated data directory (0 writes inside `.app`)
"""
from __future__ import annotations

import argparse
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.version import APP_VERSION


def generate_icns(png_src: Path, out_icns: Path) -> Path:
    """Create Retina macOS `.icns` icon from PNG via native `sips` and `iconutil`."""
    iconset = out_icns.with_suffix(".iconset")
    if iconset.exists():
        shutil.rmtree(iconset)
    iconset.mkdir(parents=True, exist_ok=True)
    sizes = [
        (16, "icon_16x16.png"),
        (32, "icon_16x16@2x.png"),
        (32, "icon_32x32.png"),
        (64, "icon_32x32@2x.png"),
        (128, "icon_128x128.png"),
        (256, "icon_128x128@2x.png"),
        (256, "icon_256x256.png"),
        (512, "icon_256x256@2x.png"),
        (512, "icon_512x512.png"),
        (1024, "icon_512x512@2x.png"),
    ]
    for sz, fname in sizes:
        subprocess.run(
            ["sips", "-z", str(sz), str(sz), str(png_src), "--out", str(iconset / fname)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(out_icns)], check=True)
    shutil.rmtree(iconset, ignore_errors=True)
    return out_icns


def build_app(dist_dir: Path) -> Path:
    if sys.platform != "darwin":
        raise SystemExit("build_macos.py deve essere eseguito su macOS.")

    png_src = ROOT / "assets" / "logo_256.png"
    icns_path = ROOT / "build" / "KaioScale.icns"
    if png_src.exists():
        generate_icns(png_src, icns_path)

    work_dir = ROOT / "build" / "pyinstaller_work"
    spec_dir = ROOT / "build" / "pyinstaller_spec"
    shutil.rmtree(work_dir, ignore_errors=True)
    shutil.rmtree(spec_dir, ignore_errors=True)
    dist_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name",
        "KaioScale",
        "--osx-bundle-identifier",
        "com.kaioscale.app",
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(spec_dir),
        "--add-data",
        f"{ROOT / 'assets'}:assets",
        "--add-data",
        f"{ROOT / 'docs'}:docs",
        "--add-data",
        f"{ROOT / 'installer' / 'setup_openfoam_macos.sh'}:installer",
        "--collect-submodules",
        "pyqtgraph",
        "--collect-submodules",
        "src.telemetry",
        "--collect-all",
        "OCP",
        "--collect-data",
        "certifi",
        "--collect-data",
        "matplotlib",
        "--hidden-import",
        "sqlite3",
        "--hidden-import",
        "matplotlib.backends.backend_qtagg",
        "--hidden-import",
        "reportlab.graphics.barcode",
        "--exclude-module",
        "tkinter",
        "--exclude-module",
        "pytest",
    ]
    if icns_path.exists():
        cmd.extend(["--icon", str(icns_path)])
    cmd.append(str(ROOT / "src" / "main.py"))

    print("[build_macos] Running PyInstaller...")
    subprocess.run(cmd, cwd=str(ROOT), check=True)

    app_bundle = dist_dir / "KaioScale.app"
    if not app_bundle.exists():
        raise RuntimeError(f"Bundle mancante: {app_bundle}")

    # Patch Info.plist metadata
    plist_p = app_bundle / "Contents" / "Info.plist"
    if plist_p.exists():
        with open(plist_p, "rb") as f:
            pl = plistlib.load(f)
        import re
        num_parts = re.findall(r"\d+", APP_VERSION)[:4]
        while len(num_parts) < 3:
            num_parts.append("0")
        pl["CFBundleDisplayName"] = "KaioScale"
        pl["CFBundleShortVersionString"] = APP_VERSION
        pl["CFBundleVersion"] = ".".join(num_parts)
        pl["LSMinimumSystemVersion"] = "12.0"
        pl["NSHighResolutionCapable"] = True
        pl["NSPrincipalClass"] = "NSApplication"
        with open(plist_p, "wb") as f:
            plistlib.dump(pl, f)

    # Ad-hoc codesign so Apple Silicon macOS executes cleanly without Mach-O signature errors
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app_bundle)], check=True)

    # Smoke-test compiled binary in isolated temp data dir & verify 0 files written inside .app
    exe_bin = app_bundle / "Contents" / "MacOS" / "KaioScale"
    assert exe_bin.exists(), f"Binario mancante: {exe_bin}"
    before_files = sorted(str(p.relative_to(app_bundle)) for p in app_bundle.rglob("*"))
    with tempfile.TemporaryDirectory(prefix="kaioscale_mac_smoke_") as tmp_data:
        env = dict(os.environ)
        env["KAIOSCALE_DATA_DIR"] = tmp_data
        env["QT_QPA_PLATFORM"] = "offscreen"
        print("[build_macos] Running compiled --smoke-test...")
        res = subprocess.run([str(exe_bin), "--smoke-test"], env=env, capture_output=True, text=True, timeout=120)
        print(res.stdout)
        if res.returncode != 0:
            print(res.stderr, file=sys.stderr)
            raise RuntimeError(f"Compiled --smoke-test failed (rc={res.returncode})")
        assert "SMOKE_TEST_OK" in res.stdout
    after_files = sorted(str(p.relative_to(app_bundle)) for p in app_bundle.rglob("*"))
    assert before_files == after_files, "Compiled app modified files inside KaioScale.app bundle!"
    print(f"[build_macos] SUCCESS: {app_bundle} (v{APP_VERSION}) verified cleanly!")
    return app_bundle


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist-dir", default=str(ROOT / "dist_macos"), help="Output directory for KaioScale.app")
    args = ap.parse_args()
    build_app(Path(args.dist_dir))


if __name__ == "__main__":
    main()
