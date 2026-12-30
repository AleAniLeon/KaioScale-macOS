"""
Application paths, writable workspace resolution, rotating file logging,
CPU core detection (N-1), and JSON preset persistence.
"""
import ctypes
import os
import shutil
import struct
import sys
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .constants import DEFAULT_SIM_CONFIG
from .proc_launcher import ensure_valid_stdio


def is_compiled_app() -> bool:
    """Detect frozen/compiled bundle (PyInstaller `sys.frozen`, Nuitka `--standalone`, or macOS `.app`)."""
    if getattr(sys, "frozen", False) or ("__compiled__" in globals()) or ("NUITKA_ONEFILE_PARENT" in os.environ):
        return True
    exe_p = Path(sys.executable)
    if ".app/contents/macos" in str(exe_p).replace("\\", "/").lower():
        return True
    return exe_p.stem.lower() == "kaioscale"


def get_macos_app_bundle() -> Path | None:
    """If running inside a macOS `KaioScale.app` bundle, return the `.app` directory Path."""
    if sys.platform != "darwin":
        return None
    for cand in (Path(sys.executable).resolve(), Path(__file__).resolve()):
        for parent in [cand, *cand.parents]:
            if parent.suffix == ".app" and (parent / "Contents").is_dir():
                return parent
    return None


def get_app_root() -> Path:
    """Return read-only application bundle directory (works in Python, PyInstaller macOS .app, and Nuitka)."""
    if is_compiled_app():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass and (Path(meipass) / "assets").is_dir():
            return Path(meipass).resolve()
        exe_dir = Path(sys.executable).resolve().parent
        if (exe_dir / "assets").is_dir():
            return exe_dir
        res_dir = exe_dir.parent / "Resources"
        if (res_dir / "assets").is_dir():
            return res_dir
        fw_dir = exe_dir.parent / "Frameworks"
        if (fw_dir / "assets").is_dir():
            return fw_dir
        return exe_dir
    return Path(__file__).resolve().parents[2]


def _is_writable_dir(p: Path) -> bool:
    try:
        p.mkdir(parents=True, exist_ok=True)
        probe = p / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except Exception:
        return False


def _local_appdata_kaioscale() -> Path:
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "KaioScale"
    elif os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "KaioScale"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")) / "KaioScale"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _is_install_directory(app_root: Path) -> bool:
    if is_compiled_app():
        return True
    norm = str(app_root).replace("\\", "/").rstrip("/").lower()
    if ".app/contents" in norm or norm.endswith(".app") or norm.startswith("/applications/"):
        return True
    home_apps = str(Path.home() / "Applications").replace("\\", "/").rstrip("/").lower()
    if norm == home_apps or norm.startswith(home_apps + "/"):
        return True
    low = str(app_root).replace("/", "\\").rstrip("\\").lower()
    if "\\appdata\\local\\programs\\" in (low + "\\") or low.endswith("\\appdata\\local\\programs"):
        return True
    prog_files = [
        os.environ.get("ProgramFiles", r"C:\Program Files").replace("/", "\\").rstrip("\\").lower(),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)").replace("/", "\\").rstrip("\\").lower(),
        os.environ.get("ProgramW6432", r"C:\Program Files").replace("/", "\\").rstrip("\\").lower(),
    ]
    return any((low == pf or low.startswith(pf + "\\")) for pf in prog_files if pf)


def get_data_root() -> Path:
    r"""
    Return writable user directory for logs, CFD runs, cache, settings, and presets.
    NEVER returns an installation directory (neither Program Files nor %LOCALAPPDATA%\Programs\KaioScale).
    """
    env_dir = os.environ.get("KAIOSCALE_DATA_DIR")
    if env_dir:
        p = Path(env_dir)
        if _is_writable_dir(p):
            return p

    app_root = get_app_root()
    if _is_install_directory(app_root):
        return _local_appdata_kaioscale()

    if _is_writable_dir(app_root / "logs"):
        return app_root

    return _local_appdata_kaioscale()


def get_assets_dir() -> Path:
    return get_app_root() / "assets"


def get_examples_dir() -> Path:
    return get_assets_dir() / "examples"


def get_logs_dir() -> Path:
    d = get_data_root() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_cache_dir() -> Path:
    d = get_data_root() / "cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_runs_dir() -> Path:
    r"""
    Return dedicated user directory for OpenFOAM cases, meshes, and run logs:
      - Windows: `%LOCALAPPDATA%\KaioScale\runs`
      - macOS:   `~/.kaioscale/runs` (space-free path required by OpenFOAM & OpenMPI —
                 `~/Library/Application Support/...` contains a space that breaks OpenFOAM!)
      - Tests:   `<KAIOSCALE_DATA_DIR>/runs` when overridden via env var.
    NEVER inside the installation folder or repository tree.
    """
    env_dir = os.environ.get("KAIOSCALE_DATA_DIR")
    if env_dir and _is_writable_dir(Path(env_dir)):
        d = Path(env_dir) / "runs"
    elif sys.platform == "darwin":
        d = Path.home() / ".kaioscale" / "runs"
    else:
        d = _local_appdata_kaioscale() / "runs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_cfd_work_dir() -> Path:
    return get_runs_dir()


def cleanup_old_runs(max_keep: int = 12) -> int:
    """
    Remove oldest completed/stale CFD run directories in `%LOCALAPPDATA%\\KaioScale\\runs`,
    preserving `_self_check_mini` and any paused case waiting to resume.
    """
    runs = get_runs_dir()
    candidates: list[tuple[float, Path]] = []
    for child in runs.iterdir():
        if not child.is_dir() or child.name.startswith("_"):
            continue
        cd = child / "system" / "controlDict"
        if cd.exists():
            try:
                txt = cd.read_text(encoding="utf-8", errors="ignore")
                if "writeNow" in txt:
                    continue
            except Exception:
                pass
        try:
            candidates.append((child.stat().st_mtime, child))
        except Exception:
            pass
    candidates.sort(key=lambda t: t[0], reverse=True)
    removed = 0
    for _, old_dir in candidates[max(1, int(max_keep)):]:
        try:
            shutil.rmtree(old_dir, ignore_errors=True)
            removed += 1
        except Exception:
            pass
    return removed


def get_presets_dir() -> Path:
    d = get_data_root() / "presets"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_exports_dir() -> Path:
    d = get_data_root() / "exports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_updates_dir() -> Path:
    d = get_data_root() / "updates"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_telemetry_dir() -> Path:
    """Dedicated isolated user storage for the standalone Telemetrie module."""
    d = get_data_root() / "telemetry"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _sysctl_int_darwin(name: bytes) -> int | None:
    if sys.platform != "darwin":
        return None
    try:
        libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
        libc.sysctlbyname.argtypes = [
            ctypes.c_char_p,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_size_t),
            ctypes.c_void_p,
            ctypes.c_size_t,
        ]
        libc.sysctlbyname.restype = ctypes.c_int
        val = ctypes.c_int(0)
        sz = ctypes.c_size_t(ctypes.sizeof(val))
        if libc.sysctlbyname(name, ctypes.byref(val), ctypes.byref(sz), None, 0) == 0 and val.value >= 1:
            return int(val.value)
    except Exception:
        pass
    return None


def detect_perf_cpu_cores() -> int:
    """
    Detect high-performance CPU cores (Apple Silicon P-cores via `hw.perflevel0.physicalcpu`).
    On non-hybrid CPUs or non-macOS systems, falls back to `detect_physical_cpu_cores()`.
    Running OpenFOAM MPI exclusively on Apple Silicon P-cores avoids MPI_Allreduce barrier
    stalls caused by slower E-cores while keeping E-cores free for macOS & UI responsiveness.
    """
    if sys.platform == "darwin":
        p_cores = _sysctl_int_darwin(b"hw.perflevel0.physicalcpu")
        if p_cores is not None and p_cores >= 1:
            return p_cores
    return detect_physical_cpu_cores()


def detect_physical_cpu_cores() -> int:
    """
    Detect true physical CPU cores (excluding SMT/HyperThreading logical siblings).
    Critical for OpenFOAM MPI performance: 1 MPI rank per physical core avoids FPU/L2
    thrashing and halves collective MPI_Allreduce barrier latency.
    """
    logical = max(1, os.cpu_count() or 2)
    if os.name == "nt":
        try:
            k32 = ctypes.windll.kernel32
            k32.GetLogicalProcessorInformationEx.argtypes = [
                ctypes.c_int,
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_ulong),
            ]
            k32.GetLogicalProcessorInformationEx.restype = ctypes.c_int
            buf_len = ctypes.c_ulong(0)
            k32.GetLogicalProcessorInformationEx(0, None, ctypes.byref(buf_len))
            if buf_len.value > 0:
                buf = ctypes.create_string_buffer(buf_len.value)
                if k32.GetLogicalProcessorInformationEx(0, buf, ctypes.byref(buf_len)):
                    raw = buf.raw
                    off = 0
                    phys = 0
                    while off + 8 <= buf_len.value:
                        rel, sz = struct.unpack_from("<II", raw, off)
                        if sz < 8:
                            break
                        if rel == 0:
                            phys += 1
                        off += sz
                    if 1 <= phys <= logical:
                        return phys
        except Exception:
            pass
    elif sys.platform == "darwin":
        val = _sysctl_int_darwin(b"hw.physicalcpu")
        if val is not None:
            return val
    else:
        try:
            seen = set()
            base = Path("/sys/devices/system/cpu")
            for p in base.glob("cpu[0-9]*/topology"):
                cid = (p / "core_id").read_text(encoding="utf-8").strip()
                pid = (p / "physical_package_id").read_text(encoding="utf-8").strip()
                seen.add((pid, cid))
            if seen:
                return len(seen)
        except Exception:
            pass
    return max(1, logical // 2) if logical >= 4 else logical


def detect_default_mpi_cores() -> int:
    """
    Return optimal MPI rank count for ~120k–420k cell OpenFOAM meshes:
      - Apple Silicon hybrid (P-cores + E-cores): use all P-cores (capped at 12) so MPI ranks
        run homogeneously at peak clock speed while E-cores keep macOS/UI cool and responsive.
      - SMT/HT x86 CPUs: 1 rank per physical core (avoids FPU/L2 thrashing & barrier contention).
      - Homogeneous non-SMT CPUs: N_phys - 1 so 1 core stays free for OS/UI.
    """
    logical = max(1, os.cpu_count() or 2)
    phys = detect_physical_cpu_cores()
    if sys.platform == "darwin":
        perf = detect_perf_cpu_cores()
        if 1 <= perf < phys:
            return max(1, min(perf, 12))
    if logical > phys:
        return max(1, min(phys, 12))
    return max(1, min(phys - 1, 12))


def setup_logging(level=logging.INFO) -> logging.Logger:
    ensure_valid_stdio()
    logger = logging.getLogger("KaioScale")
    if logger.handlers:
        return logger
    logger.setLevel(level)
    log_file = get_logs_dir() / "kaioscale.log"
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    fh = RotatingFileHandler(str(log_file), maxBytes=2_000_000, backupCount=4, encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    if sys.stdout is not None and hasattr(sys.stdout, "write"):
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        logger.addHandler(sh)
    return logger


def save_preset_json(path: str, sim_config: dict, matrix: list | None = None) -> None:
    payload = {
        "schema": "kaioscale_preset_v1",
        "sim_config": sim_config,
        "cfd_matrix": matrix,
    }
    Path(path).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def load_preset_json(path: str) -> tuple[dict, list | None]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    cfg = dict(DEFAULT_SIM_CONFIG)
    cfg.update(raw.get("sim_config", {}))
    matrix = raw.get("cfd_matrix")
    return cfg, matrix
