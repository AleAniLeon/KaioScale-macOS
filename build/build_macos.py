"""
Native macOS Standalone `.app` Builder for KaioScale (Apple Silicon & Intel).
  1. Generates Retina `KaioScale.icns` from `assets/logo_256.png` via `sips` + `iconutil`
  2. Compiles lean standalone `dist/KaioScale.app` bundle via PyInstaller (`--onedir --windowed`)
     with unused Qt6 WebEngine/Quick/Qml/Multimedia/3D/Pdf/test bloat excluded
  3. Prunes leftover type stubs, test suites, sample data, and unused Qt frameworks from `.app`
  4. Injects macOS High-DPI / bundle metadata into `Info.plist`
  5. Ad-hoc codesigns `dist/KaioScale.app` for Apple Silicon execution
  6. Runs `--smoke-test` on the compiled binary in an isolated data directory (0 writes inside `.app`)
"""
from __future__ import annotations

import argparse
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.version import APP_VERSION

# Unused heavy Python / Qt6 modules excluded cleanly to keep KaioScale.app fast & lean
_EXCLUDED_MODULES: tuple[str, ...] = (
    "tkinter",
    "pytest",
    "unittest",
    "pydoc",
    "doctest",
    "pdb",
    "IPython",
    "jupyter",
    "scipy",
    "PIL.ImageTk",
    "pyqtgraph.examples",
    "pyqtgraph.opengl",
    "matplotlib.tests",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel",
    "PySide6.QtWebSockets",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQuickControls2",
    "PySide6.QtQuick3D",
    "PySide6.QtQml",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DExtras",
    "PySide6.QtDesigner",
    "PySide6.QtBluetooth",
    "PySide6.QtLocation",
    "PySide6.QtPositioning",
    "PySide6.QtSensors",
    "PySide6.QtNfc",
    "PySide6.QtVirtualKeyboard",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtSql",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtTest",
    "PySide6.QtTextToSpeech",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtStateMachine",
    "PySide6.QtNetworkAuth",
)

_PRUNE_QT_FRAMEWORKS: tuple[str, ...] = (
    "QtWebEngineCore.framework",
    "QtWebEngineWidgets.framework",
    "QtWebEngineQuick.framework",
    "QtQuick.framework",
    "QtQuickWidgets.framework",
    "QtQuickControls2.framework",
    "QtQuick3D.framework",
    "QtQml.framework",
    "QtQmlModels.framework",
    "QtQmlMeta.framework",
    "QtQmlWorkerScript.framework",
    "QtMultimedia.framework",
    "QtMultimediaWidgets.framework",
    "QtPdf.framework",
    "QtPdfWidgets.framework",
    "QtDesigner.framework",
    "QtDesignerComponents.framework",
    "Qt3DCore.framework",
    "Qt3DRender.framework",
    "QtCharts.framework",
    "QtSql.framework",
    "QtBluetooth.framework",
    "QtLocation.framework",
    "QtPositioning.framework",
    "QtSensors.framework",
    "QtVirtualKeyboard.framework",
    "QtWebSockets.framework",
    "QtWebChannel.framework",
    "QtTest.framework",
    "QtShaderTools.framework",
)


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


def _prune_bundle_bloat(app_bundle: Path) -> int:
    """Remove unused Qt6 frameworks, type stubs, sample data, and test dirs inside `.app`."""
    saved_bytes = 0
    fw_root = app_bundle / "Contents" / "Frameworks"
    if not fw_root.is_dir():
        return 0

    def _rm(p: Path):
        nonlocal saved_bytes
        if not p.exists():
            return
        try:
            if p.is_dir() and not p.is_symlink():
                saved_bytes += sum(f.stat().st_size for f in p.rglob("*") if f.is_file() and not f.is_symlink())
                shutil.rmtree(p, ignore_errors=True)
            else:
                saved_bytes += p.stat().st_size if not p.is_symlink() else 0
                p.unlink(missing_ok=True)
        except OSError:
            pass

    # 1. Unused heavy Qt6 frameworks & PySide6 translations/examples
    for fw_name in _PRUNE_QT_FRAMEWORKS:
        for hit in list(fw_root.rglob(fw_name)):
            _rm(hit)

    for rel_prune in (
        "matplotlib/mpl-data/sample_data",
        "pyqtgraph/examples",
        "PySide6/Qt/translations",
        "PySide6/Qt/qml",
        "PySide6/examples",
    ):
        _rm(fw_root / rel_prune)

    # 2. Type stubs (*.pyi) and bundled test directories
    for stub in list(fw_root.rglob("*.pyi")):
        _rm(stub)
    for tdir in list(fw_root.rglob("tests")):
        if tdir.is_dir() and "src" not in tdir.parts:
            _rm(tdir)

    return saved_bytes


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
        "pyqtgraph",
        "--hidden-import",
        "pyqtgraph.graphicsItems",
        "--hidden-import",
        "matplotlib.backends.backend_qtagg",
        "--hidden-import",
        "reportlab.graphics.barcode",
    ]
    for mod in _EXCLUDED_MODULES:
        cmd.extend(["--exclude-module", mod])
    if icns_path.exists():
        cmd.extend(["--icon", str(icns_path)])
    cmd.append(str(ROOT / "src" / "main.py"))

    print("[build_macos] Running PyInstaller (lean macOS bundle)...")
    subprocess.run(cmd, cwd=str(ROOT), check=True)

    app_bundle = dist_dir / "KaioScale.app"
    if not app_bundle.exists():
        raise RuntimeError(f"Bundle mancante: {app_bundle}")

    pruned_b = _prune_bundle_bloat(app_bundle)
    print(f"[build_macos] Debloated {pruned_b / (1024 * 1024):.1f} MB of unused frameworks/stubs/tests from KaioScale.app")

    # Patch Info.plist metadata
    plist_p = app_bundle / "Contents" / "Info.plist"
    if plist_p.exists():
        with open(plist_p, "rb") as f:
            pl = plistlib.load(f)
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
