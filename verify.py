"""Automated verification for agentcost-guard-action (0 CJK + functional checks)."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CJK_RE = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")


def main() -> int:
    # 1. CJK scan + action.yml description length check (GitHub Marketplace max 125 chars)
    for p in ROOT.iterdir():
        if p.is_file():
            txt = p.read_text(encoding="utf-8", errors="replace")
            assert not CJK_RE.search(txt), f"CJK found in {p.name}"
    ayml = (ROOT / "action.yml").read_text(encoding="utf-8")
    m = re.search(r"^description:\s*'([^']+)'", ayml, re.M)
    assert m and len(m.group(1)) <= 125, f"action.yml description too long: {m.group(1) if m else 'missing'}"

    # 2. Functional test: clean dir passes, leaked dir fails, localhost DB ignored
    with tempfile.TemporaryDirectory(dir=str(ROOT.parent)) as td:
        clean_dir = Path(td) / "clean"
        clean_dir.mkdir()
        (clean_dir / "config.env").write_text("DATABASE_URL=postgres://dev:pass@localhost:5432/test\n", encoding="utf-8")
        out_file = Path(td) / "gh_out.txt"
        sum_file = Path(td) / "gh_sum.md"
        env = dict(os.environ, ACG_SCAN_PATH=str(clean_dir), ACG_FAIL_ON_SECRETS="true",
                   ACG_MODEL="claude-opus-4-1", ACG_MAX_USD="25",
                   GITHUB_OUTPUT=str(out_file), GITHUB_STEP_SUMMARY=str(sum_file))
        r_clean = subprocess.run([sys.executable, str(ROOT / "scan.py")], env=env, capture_output=True, text=True)
        assert r_clean.returncode == 0, f"Clean dir failed: {r_clean.stdout} {r_clean.stderr}"
        assert "secrets_found=0" in out_file.read_text(encoding="utf-8")
        assert "PASS (0 leaks)" in sum_file.read_text(encoding="utf-8")

        dirty_dir = Path(td) / "dirty"
        dirty_dir.mkdir()
        fake_key = "sk-" + "ant-" + "api03-1234567890abcdefghijklmnop"
        (dirty_dir / ".env").write_text(f"ANTHROPIC_API_KEY={fake_key}\n", encoding="utf-8")
        env2 = dict(env, ACG_SCAN_PATH=str(dirty_dir))
        r_dirty = subprocess.run([sys.executable, str(ROOT / "scan.py")], env=env2, capture_output=True, text=True)
        assert r_dirty.returncode == 1, f"Dirty dir should fail: {r_dirty.stdout}"
        assert "ANTHROPIC_KEY" in r_dirty.stdout

    print("AGENTCOST_GUARD_ACTION_VERIFY: 6/6 PASS (0 CJK, Marketplace desc <= 125)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
