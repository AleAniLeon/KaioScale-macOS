"""
Native macOS Feature, UI, CFD, Blade Detection, Comparison Layout & OTA Test Suite.
Runs cleanly on both macOS (Apple Silicon / Intel) and cross-platform dev hosts.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
from PySide6.QtWidgets import QApplication

from src.cfd.environment import write_case_runner_script
from src.core.version import APP_VERSION, OTA_GITHUB_REPO
from src.ui.main_window import KaioScaleMainWindow
from src.ui.widgets.prop_3d_viewer import _compute_blade_ids


def test_macos_version_and_cfd_runner_scripts(tmp_path):
    assert APP_VERSION.startswith("3.")
    assert OTA_GITHUB_REPO == "AleAniLeon/KaioScale-macOS"

    # 1. Native Homebrew macOS OpenFOAM runner script
    case_mac = tmp_path / "mac_native_case"
    case_mac.mkdir()
    btype, cmd = write_case_runner_script(
        str(case_mac),
        {
            "active_backend": "macos_native",
            "macos_openfoam": {"available": True, "mode": "wrapper", "wrapper": "/opt/homebrew/bin/openfoam2412", "has_mpi": True},
        },
        reuse_mesh=False,
        is_resuming=False,
        n_procs=4,
    )
    assert btype == "macos_native"
    eff_cmd = cmd[2:] if cmd[:2] == ["caffeinate", "-i"] else cmd
    assert eff_cmd[0] == "/opt/homebrew/bin/openfoam2412"
    assert eff_cmd[1] == "bash"
    sh_txt = (case_mac / "run_macos.sh").read_text(encoding="utf-8")
    assert "snappyHexMesh" in sh_txt and "interFoam -parallel" in sh_txt
    assert "/opt/homebrew/bin" in sh_txt
    assert "OMP_NUM_THREADS=1" in sh_txt
    assert "OPENBLAS_NUM_THREADS=1" in sh_txt
    assert "VECLIB_MAXIMUM_THREADS=1" in sh_txt
    assert "FOAM_SIGFPE=false" in sh_txt
    assert "unset FOAM_SETNAN" in sh_txt
    assert "unset DYLD_LIBRARY_PATH" not in sh_txt
    assert 'export TMPDIR="$KS_TMPDIR"' in sh_txt
    assert "PMIX_MCA_ptl_base_if_include" not in sh_txt
    assert "KS_TMPDIR=" in sh_txt
    assert "mpirun --help" in sh_txt

    # 2. Docker / Colima OpenFOAM v2412 runner script
    case_doc = tmp_path / "mac_docker_case"
    case_doc.mkdir()
    btype2, cmd2 = write_case_runner_script(
        str(case_doc),
        {
            "active_backend": "docker_openfoam",
            "docker_openfoam": {"available": True, "docker_exe": "/usr/local/bin/docker", "image": "microfluidica/openfoam:2412"},
        },
        reuse_mesh=True,
        is_resuming=False,
        n_procs=4,
    )
    assert btype2 == "docker_openfoam"
    assert "docker" in cmd2[0] and "microfluidica/openfoam:2412" in cmd2
    if sys.platform != "win32":
        for sh_p in (case_mac / "run_macos.sh", case_doc / "run_macos.sh", ROOT / "installer" / "setup_openfoam_macos.sh"):
            r = subprocess.run(["/bin/bash", "-n", str(sh_p)], capture_output=True, text=True, timeout=10)
            assert r.returncode == 0, f"Bash syntax error in {sh_p}: {r.stderr}"


def test_macos_all_ui_features_blades_dock_cancel_comparison_and_rings():
    app = QApplication.instance() or QApplication([])
    win = KaioScaleMainWindow(lang="it", autoload_default=True)
    win.resize(1380, 880)
    win.show()
    app.processEvents()

    # 1. Topological 3D blade detection finds 3 balanced blades
    tris = win.tab_prop.viewer_3d._canvas._tris
    ctrs = win.tab_prop.viewer_3d._canvas._centers
    bids = _compute_blade_ids(ctrs, 3, tris=tris)
    counts = [int(np.sum(bids == i)) for i in range(3)]
    assert all(c > 100 for c in counts), f"Unexpected blade counts: {counts}"

    # 2. Bottom dock stays aligned inside capsule when adding a 4th custom propeller
    bar = win.tabs.bottom_bar
    bar.sync_active_propeller("A-019", "/tmp/A-019.stp")
    for _ in range(5):
        app.processEvents()
    bar_pos = bar._bar_box.mapTo(bar, bar._bar_box.rect().topLeft())
    assert bar._pill_x >= bar_pos.x() - 1
    assert (bar._pill_x + bar._pill_w) <= (bar_pos.x() + bar._bar_box.width() + 1)

    # 3. CFD Cancel transitions running point A -> Annullato and stops spinner
    win.tab_sim.set_point_status("A_highJ", "running")
    win.tab_sim.mark_cancelled()
    assert win.tab_sim._point_status["A_highJ"] == "cancelled"
    assert win.tab_sim._point_cards["A_highJ"].lbl_status.text() == "Annullato"

    # 4. Comparison tab with 4 propellers keeps Vmax card inside window bounds & shows all 4 rows
    win._add_current_to_comparison()
    base_item = win._comparison_items[0]
    for nm in ("USA", "B-004-2", "A-019"):
        c = dict(base_item)
        c["name"] = nm
        win._comparison_items.append(c)
    win.tab_cmp.refresh_comparison(win._comparison_items)
    win.tabs.setCurrentIndex(4)
    for _ in range(5):
        app.processEvents()
    assert win.tab_cmp.tbl_cmp.rowCount() == 4
    vmax_card = win.tab_cmp.pill_bars.parentWidget()
    vmax_right = vmax_card.mapTo(win, vmax_card.rect().bottomRight()).x()
    assert vmax_right <= win.width(), f"Vmax card clipped: {vmax_right} > {win.width()}"

    # 5. ArcGauge replay animation triggers cleanly on Results & Comparison tabs
    win.tabs.setCurrentIndex(3)
    win.tab_res.replay_gauge_animations()
    win.tabs.setCurrentIndex(4)
    win.tab_cmp.replay_gauge_animations()
    app.processEvents()

    win.close()


def test_macos_homebrew_script_ssl_certifi_and_ota_relaunch(tmp_path):
    """Verify native macOS OpenFOAM v2412 installer (SHA-256 verified, zero Homebrew dependency), TLS CA context, and OTA relaunch."""
    import ssl
    from src.core.updater import _build_ssl_context, build_macos_apply_update_script

    setup_sh = (ROOT / "installer" / "setup_openfoam_macos.sh").read_text(encoding="utf-8")
    assert "--no-quarantine" not in setup_sh, "Deprecated --no-quarantine breaks Homebrew 5.x!"
    assert "openfoam2412-app-arm64.zip" in setup_sh
    assert "openfoam2412-app-x86_64.zip" in setup_sh
    assert "shasum -a 256" in setup_sh
    assert "ditto -xk" in setup_sh
    assert "NONINTERACTIVE=1" in setup_sh
    assert "bash -c" in setup_sh

    ctx = _build_ssl_context()
    assert isinstance(ctx, ssl.SSLContext)
    stats = ctx.cert_store_stats()
    assert stats.get("x509_ca", 0) > 0, f"TLS SSLContext loaded 0 root CA certificates: {stats}"

    dummy_pkg = tmp_path / "KaioScale_macOS_Patch_v1.0.4.zip"
    dummy_pkg.write_bytes(b"PK")
    sh_p = build_macos_apply_update_script(
        "macos_zip",
        dummy_pkg,
        tmp_path / "KaioScale.app",
        wait_pid=999999,
        relaunch_target=tmp_path / "KaioScale.app",
        log_path=tmp_path / "ota.log",
    )
    sh_txt = sh_p.read_text(encoding="utf-8")
    assert "xattr -dr com.apple.quarantine" in sh_txt
    assert 'touch "$APP_BUNDLE"' in sh_txt
    assert 'open -n "$LAUNCH_TARGET"' in sh_txt
    assert 'Contents/MacOS/KaioScale' in sh_txt
    if sys.platform != "win32":
        r = subprocess.run(["/bin/bash", "-n", str(sh_p)], capture_output=True, text=True, timeout=10)
        assert r.returncode == 0, f"Syntax error in apply_ota_update.sh: {r.stderr}"


def test_glass_slider_exact_mouse_mapping_and_apple_silicon_pcores(monkeypatch):
    """Verify GlassSlider maps mouse clicks/drags 1:1 (no macOS QStyle pageStep jumps) and Apple Silicon P-core MPI scaling."""
    from PySide6.QtCore import Qt, QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    from src.ui.components.controls import GlassSlider
    from src.ui.widgets.glass_popover import GlassQuickPopover
    from src.ui.glass_engine import GlassBackdropWidget
    from src.core import config as cfg_mod

    app = QApplication.instance() or QApplication([])
    sld = GlassSlider(Qt.Horizontal, unit="%")
    sld.setRange(0, 100)
    sld.resize(224, 34)  # pad=12 -> span_w=200 px -> 2 px per 1%
    sld.show()
    app.processEvents()

    moved_vals: list[int] = []
    released_cnt = [0]
    sld.sliderMoved.connect(moved_vals.append)
    sld.sliderReleased.connect(lambda: released_cnt.__setitem__(0, released_cnt[0] + 1))

    # Click at 25% (x = 12 + 50 = 62) -> exact 25 (no pageStep=10 jump!)
    ev_press = QMouseEvent(QEvent.MouseButtonPress, QPointF(62.0, 17.0), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
    sld.mousePressEvent(ev_press)
    assert sld.value() == 25

    # Drag smoothly to 75% (x = 12 + 150 = 162) -> exact 75
    ev_move = QMouseEvent(QEvent.MouseMove, QPointF(162.0, 17.0), Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
    sld.mouseMoveEvent(ev_move)
    assert sld.value() == 75
    assert 75 in moved_vals

    # Drag to 100% (x = 212) -> exact 100
    ev_end = QMouseEvent(QEvent.MouseMove, QPointF(212.0, 17.0), Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
    sld.mouseMoveEvent(ev_end)
    assert sld.value() == 100

    # Release emits sliderReleased
    ev_rel = QMouseEvent(QEvent.MouseButtonRelease, QPointF(212.0, 17.0), Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
    sld.mouseReleaseEvent(ev_rel)
    assert released_cnt[0] == 1
    sld.close()

    # GlassQuickPopover syncs without crashing and pauses backdrop when inactive
    pop = GlassQuickPopover()
    pop.sync_from_manager()
    pop.close()

    bd = GlassBackdropWidget()
    bd.set_window_active(False)
    assert not bd._drift_timer.isActive()
    bd.close()

    # Apple Silicon P-core hybrid scaling: e.g. M3 Pro (6 P-cores + 6 E-cores = 12 phys) -> 6 MPI ranks on P-cores!
    monkeypatch.setattr(cfg_mod.sys, "platform", "darwin")
    monkeypatch.setattr(cfg_mod.os, "cpu_count", lambda: 12)
    monkeypatch.setattr(cfg_mod, "detect_physical_cpu_cores", lambda: 12)
    monkeypatch.setattr(cfg_mod, "detect_perf_cpu_cores", lambda: 6)
    assert cfg_mod.detect_default_mpi_cores() == 6
