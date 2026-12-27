"""
Security & Architecture Enforcement Tests for External Process Execution & WSL Quoting:
  1. Zero raw `subprocess` calls anywhere in `src/` outside `src/core/proc_launcher.py`.
  2. WSL path translation & generated `run_wsl.sh` safely single-quote paths containing
     spaces, parentheses, `$()`, backticks, or semicolons (preventing command injection)
     and reject NUL / newline control characters.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest

from src.core.proc_launcher import sh_quote, windows_to_wsl_path
from src.cfd.environment import write_case_runner_script


def test_only_centralized_launcher_uses_subprocess_in_src():
    allowed = {Path("src/core/proc_launcher.py")}
    violations = []
    for fp in (ROOT / "src").rglob("*.py"):
        rel = fp.relative_to(ROOT)
        if rel in allowed:
            continue
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"^\s*(import\s+subprocess|from\s+subprocess\s+import)\b", txt, flags=re.MULTILINE):
            violations.append(str(rel))
    assert not violations, f"Only src/core/proc_launcher.py may import stdlib subprocess! Found: {violations}"


def test_wsl_path_quoting_blocks_spaces_and_metacharacters(tmp_path):
    # Verify Windows drive -> /mnt/<drive> translation on all platforms
    win_tricky = r"C:\Users\User With Spaces (Test) $HOME `id`; echo pwned"
    wsl_win = windows_to_wsl_path(win_tricky)
    assert wsl_win.startswith("/mnt/c/")
    assert "$HOME" in wsl_win

    tricky_dir = tmp_path / "User With Spaces (Test) $HOME `id`; echo pwned"
    tricky_dir.mkdir(parents=True, exist_ok=True)

    wsl_p = windows_to_wsl_path(str(tricky_dir))
    if sys.platform == "win32":
        assert wsl_p.startswith("/mnt/")
    else:
        assert wsl_p.startswith("/")
    assert "$HOME" in wsl_p

    backend_info = {
        "active_backend": "wsl2",
        "wsl_openfoam": {
            "available": True,
            "distro": "Ubuntu-24.04",
            "wsl_exe": "wsl.exe",
            "wsl_user": "root",
        },
    }
    btype, cmd = write_case_runner_script(str(tricky_dir), backend_info, reuse_mesh=False, is_resuming=False, n_procs=4)
    assert btype == "wsl2"
    # Direct argv list (shell=False) prevents outer Windows shell injection
    assert cmd[:6] == ["wsl.exe", "-d", "Ubuntu-24.04", "-u", "root", "--"]

    # Inside run_wsl.sh, cd target MUST be POSIX single-quoted via shlex.quote so $HOME and `id` cannot expand!
    sh_txt = (tricky_dir / "run_wsl.sh").read_text(encoding="utf-8")
    expected_cd = f"cd {sh_quote(wsl_p)}"
    assert expected_cd in sh_txt, f"Unsafe unquoted cd in run_wsl.sh!\nExpected: {expected_cd}\nGot:\n{sh_txt}"

    # Control characters (newlines / NUL) must be rejected outright
    with pytest.raises(ValueError):
        windows_to_wsl_path("C:\\Temp\\bad\nrm -rf /")
    with pytest.raises(ValueError):
        windows_to_wsl_path("C:\\Temp\\bad\x00path")
