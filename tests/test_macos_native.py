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


def test_builtin_reference_propellers_fallback_and_3ref_comparison(tmp_path):
    """
    Even when private CAD files (USA.stp / B-004-2.stp) are NOT bundled in assets/examples/,
    loading USA, B-004-2, and 'Confronta con 3 Riferimenti' must succeed cleanly with exact
    OpenFOAM v2412 cached CFD results and calibrated metrology!
    """
    from src.core.config import get_examples_dir
    from src.geometry.step_loader import load_reference_propeller

    # Verify fallback explicitly against an isolated examples dir containing ONLY F125_OPT_V2.step
    isolated_ex = tmp_path / "examples"
    isolated_ex.mkdir()
    src_opt = get_examples_dir() / "F125_OPT_V2.step"
    assert src_opt.is_file()
    (isolated_ex / "F125_OPT_V2.step").write_bytes(src_opt.read_bytes())

    pd_usa = load_reference_propeller("USA.stp", examples_dir=isolated_ex)
    pd_b004 = load_reference_propeller("B-004-2.stp", examples_dir=isolated_ex)
    assert pd_usa["name"] == "USA"
    assert pd_usa["geom_hash"] == "b209b797cf59bec5"
    assert pd_usa["is_builtin_reference"] is True
    assert abs(pd_usa["metrology"]["D_mm"] - 169.21) < 0.05
    assert abs(pd_usa["metrology"]["pitch_chord_07_in"] - 10.64) < 0.02
    assert len(pd_usa["aligned_tris_mm"]) > 1000

    assert pd_b004["name"] == "B-004-2"
    assert pd_b004["geom_hash"] == "024962c0f1c8b2d5"
    assert pd_b004["is_builtin_reference"] is True
    assert abs(pd_b004["metrology"]["D_mm"] - 165.0) < 0.05
    assert abs(pd_b004["metrology"]["pitch_chord_07_in"] - 9.77) < 0.02
    assert len(pd_b004["aligned_tris_mm"]) > 1000

    # End-to-end GUI: load USA, B-004-2, and Confronta con 3 Riferimenti with zero errors
    app = QApplication.instance() or QApplication([])
    win = KaioScaleMainWindow(lang="it", autoload_default=True)
    win._load_example_prop("USA.stp", auto_sim=True, sync_override=True)
    assert win._prop_data is not None and win._prop_data["name"] == "USA"
    assert win._last_sim_results is not None
    assert win._last_sim_results["data_source"] == "cfd_real"
    assert abs(win._last_sim_results["lap"]["vmax_kmh"] - 131.28) < 0.5

    win._load_example_prop("B-004-2.stp", auto_sim=True, sync_override=True)
    assert win._prop_data is not None and win._prop_data["name"] == "B-004-2"
    assert win._last_sim_results["data_source"] == "cfd_real"
    assert abs(win._last_sim_results["lap"]["vmax_kmh"] - 124.22) < 0.5

    win._clear_comparison()
    win._load_all_3_examples_into_comparison()
    names = [it["name"] for it in win._comparison_items]
    assert set(names) >= {"F125_OPT_V2", "USA", "B-004-2"}
    assert win.tab_cmp.tbl_cmp.rowCount() == 3
    win.close()


def test_bottom_dock_and_comparison_support_8_propellers_and_block_9th():
    """Bottom dock and comparison must hold up to 8 propellers, warn on 9th, and sync removal."""
    from src.ui.main_window import MAX_COMPARISON_PROPELLERS

    app = QApplication.instance() or QApplication([])
    win = KaioScaleMainWindow(lang="it", autoload_default=True)
    win.resize(1280, 760)
    win.show()
    app.processEvents()

    bar = win.tabs.bottom_bar
    assert MAX_COMPARISON_PROPELLERS == 8
    assert bar.MAX_SLOTS == 8
    assert bar.count() == 3  # F125_OPT_V2, USA, B-004-2

    # Add 5 custom propellers -> total 8 slots filled cleanly!
    for i in range(1, 6):
        ok = bar.sync_active_propeller(f"Custom_{i}", f"/tmp/Custom_{i}.stp")
        assert ok is True
    assert bar.count() == 8
    app.processEvents()

    # All 8 pills + '+' button must remain inside 1280px window width!
    add_right = bar._btn_add.mapTo(bar, bar._btn_add.rect().bottomRight()).x()
    assert add_right <= bar.width() + 2, f"8-propeller dock overflowed 1280px bar: {add_right} > {bar.width()}"

    # Attempting to add a 9th propeller must be refused cleanly
    assert bar.is_full_for("Custom_9", "/tmp/Custom_9.stp") is True
    assert bar.sync_active_propeller("Custom_9", "/tmp/Custom_9.stp") is False
    assert bar.count() == 8

    # Comparison list also enforces 8-propeller cap and removal frees dock slot
    win._comparison_items.clear()
    base_pd = dict(win._prop_data)
    base_sim = dict(win._last_sim_results)
    for i in range(8):
        pd_i = dict(base_pd)
        pd_i["name"] = f"Custom_{i}" if i >= 3 else ("F125_OPT_V2", "USA", "B-004-2")[i]
        pd_i["geom_hash"] = f"hash_{i:04d}"
        win._comparison_items.append({"name": pd_i["name"], "prop_data": pd_i, "sim": base_sim})

    # Trying to add a 9th distinct propeller to comparison must not exceed 8
    win._prop_data = dict(base_pd, name="Custom_9", geom_hash="hash_0009")
    win._last_sim_results = base_sim
    win._add_current_to_comparison()
    assert len(win._comparison_items) == 8

    # Removing one propeller from comparison frees its slot in BOTH comparison and bottom dock
    bar.sync_active_propeller("Custom_1", "/tmp/Custom_1.stp")
    rem_idx = next(idx for idx, it in enumerate(win._comparison_items) if it["name"] == "Custom_4")
    win._remove_comparison_row(rem_idx)
    assert len(win._comparison_items) == 7
    assert bar.count() == 7
    assert bar.is_full_for("Custom_9", "/tmp/Custom_9.stp") is False
    win.close()


def test_macos_vibrancy_behind_content_view_legible_transparency_and_true_fullscreen(monkeypatch):
    """
    Verify:
      1. `_attach_macos_vibrancy_view` attaches NSVisualEffectView to `[contentView superview]`
         positioned NSWindowBelow (-1) relativeTo `contentView` (NEVER as child of `contentView`!).
      2. At 100% transparency, FrostedGlassCard stays genuinely translucent AND clearly legible
         (alpha >= 65 and <= 145) so the UI never disappears.
      3. On macOS, `toggle_window_fullscreen_or_maximize` enters true Full Screen with Dock &
         Menu Bar auto-hide (`NS_APP_PRESENTATION_FULLSCREEN == 0x0A`) and restores cleanly on exit.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    from src.ui import frameless_window as fw_mod
    from src.ui import mica as mica_mod
    from src.ui.design_tokens import get_theme_manager
    from src.ui.glass_engine import FrostedGlassCard

    # 1. Verify AppKit vibrancy view hierarchy ordering (sibling below contentView, NEVER child!)
    calls: list[tuple] = []

    def _fake_msg(_objc, target, sel_name, restype=None, argtypes=(), *args):
        calls.append((target, sel_name, args))
        if sel_name == b"superview":
            return 9001  # NSThemeFrame / NSNextStepFrame
        return None

    monkeypatch.setattr(mica_mod, "_macos_msg", _fake_msg)
    ok = mica_mod._attach_macos_vibrancy_view(object(), content_view=1001, ve_ptr=2002)
    assert ok is True
    assert any(
        t == 9001 and sel == b"addSubview:positioned:relativeTo:" and args == (2002, -1, 1001)
        for (t, sel, args) in calls
    ), f"NSVisualEffectView was not attached behind contentView in superview: {calls}"
    assert not any(
        t == 1001 and sel == b"addSubview:positioned:relativeTo:"
        for (t, sel, _args) in calls
    ), "NSVisualEffectView MUST NEVER be added as a child subview of Qt's contentView!"

    # 2. Verify FrostedGlassCard remains clearly visible (never vanishes) even at 100% transparency
    app = QApplication.instance() or QApplication([])
    tm = get_theme_manager()
    orig = (tm.transparency, tm.glass_tint)
    try:
        tm.set_os_accessibility_override(transparency_enabled=True, high_contrast=False)
        tm.set_glass_tint(58, persist=False)
        tm.set_transparency(100, persist=False)
        card = FrostedGlassCard(radius=24, elevated=True)
        card.setAttribute(Qt.WA_TranslucentBackground, True)
        card.resize(320, 180)
        card.show()
        app.processEvents()
        img = QImage(320, 180, QImage.Format_RGBA8888)
        img.fill(Qt.transparent)
        card.render(img)
        arr = np.frombuffer(bytes(img.constBits()), dtype=np.uint8).reshape((180, 320, 4))
        med_alpha = float(np.median(arr[30:150, 40:280, 3]))
        assert 70.0 <= med_alpha <= 150.0, f"Card alpha at 100% transparency out of legible glass band: {med_alpha}"
        card.close()
    finally:
        tm.set_os_accessibility_override(transparency_enabled=None, high_contrast=None)
        tm.set_transparency(orig[0], persist=False)
        tm.set_glass_tint(orig[1], persist=False)

    # 3. Verify macOS true Full Screen toggles presentation options (auto-hide Dock & Menu Bar)
    assert mica_mod.NS_APP_PRESENTATION_FULLSCREEN == 0x0A
    pres_events: list[bool] = []
    monkeypatch.setattr(fw_mod.sys, "platform", "darwin")
    monkeypatch.setattr(fw_mod, "set_macos_fullscreen_presentation", lambda _w, fs: pres_events.append(bool(fs)) or True)
    monkeypatch.setattr(fw_mod, "apply_window_backdrop", lambda *_a, **_kw: True)

    class _DummyWin:
        def __init__(self):
            self._fs = False

        def isFullScreen(self):
            return self._fs

        def isMaximized(self):
            return False

        def showFullScreen(self):
            self._fs = True

        def showNormal(self):
            self._fs = False

        def geometry(self):
            return None

        def setGeometry(self, _g):
            pass

        def screen(self):
            return None

    dw = _DummyWin()
    fw_mod.toggle_window_fullscreen_or_maximize(dw)
    assert dw.isFullScreen() is True
    assert pres_events == [True]
    fw_mod.toggle_window_fullscreen_or_maximize(dw)
    assert dw.isFullScreen() is False
    assert pres_events == [True, False]
