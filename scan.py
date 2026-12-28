"""Zero-dependency GitHub Action scanner for AgentCost Guard (MIT, 0 CJK)."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

SECRET_RULES: List[Tuple[str, re.Pattern[str]]] = [
    ("OPENAI_KEY", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b")),
    ("ANTHROPIC_KEY", re.compile(r"\bsk-ant-(?:api\d{2}-)?[A-Za-z0-9_-]{20,}\b")),
    ("GITHUB_PAT", re.compile(r"\b(?:ghp|gho|ghu|ghs)_[A-Za-z0-9]{30,}\b")),
    ("AWS_ACCESS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("STRIPE_CREEM_KEY", re.compile(r"\b(?:sk_live|rk_live|creem_live)_[A-Za-z0-9]{16,}\b")),
    ("GOOGLE_API_KEY", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("PEM_PRIVATE_KEY", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    (
        "PROD_DB_URI",
        re.compile(
            r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://"
            r"[^:\s\"']+:[^@\s\"']+@(?!localhost\b|127\.0\.0\.1\b|0\.0\.0\.0\b|example\.com\b|db\b)[A-Za-z0-9._-]+",
            re.I,
        ),
    ),
]

MODEL_RATES: Dict[str, Tuple[str, float, float, float]] = {
    "gpt-6.3-astra": ("GPT-6.3 Astra", 8.0, 0.4, 40.0),
    "claude-opus-4-1": ("Claude Opus 4.1", 15.0, 1.5, 75.0),
    "claude-sonnet-4-5": ("Claude Sonnet 4.5", 3.0, 0.3, 15.0),
    "gemini-2.5-pro": ("Gemini 2.5 Pro", 1.25, 0.125, 10.0),
    "deepseek-v4-pro": ("DeepSeek V4 Pro", 0.55, 0.07, 2.19),
}

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target", ".next"}
ALLOWED_EXTS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".yml", ".yaml", ".toml",
    ".env", ".ini", ".cfg", ".sh", ".ps1", ".md", ".txt", ".go", ".rs", ".rb", ".php",
}
MAX_FILE_BYTES = 512 * 1024


def scan_directory(root: Path) -> Tuple[int, List[Dict[str, object]]]:
    files_scanned = 0
    findings: List[Dict[str, object]] = []
    if not root.exists():
        return 0, findings
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fname in filenames:
            fpath = Path(dirpath) / fname
            if fpath.suffix.lower() not in ALLOWED_EXTS and not fname.startswith(".env"):
                continue
            if fname in ("package-lock.json", "yarn.lock", "pnpm-lock.yaml"):
                continue
            try:
                if fpath.stat().st_size > MAX_FILE_BYTES:
                    continue
                text = fpath.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            files_scanned += 1
            rel = str(fpath.relative_to(root)).replace("\\", "/")
            for lineno, line in enumerate(text.splitlines(), 1):
                for rule_id, pattern in SECRET_RULES:
                    if pattern.search(line):
                        findings.append({"file": rel, "line": lineno, "rule": rule_id})
    return files_scanned, findings


def simulate_runaway(model_key: str, cap_usd: float) -> Tuple[str, float, float]:
    label, in_m, cached_m, out_m = MODEL_RATES.get(model_key, MODEL_RATES["claude-opus-4-1"])
    # 24h x 60 turns/hr x 4x runaway multiplier with 65% cache hit rate
    calls = 24 * 60 * 4
    fresh_in = calls * 45000 * 0.35
    cached_in = calls * 45000 * 0.65
    out_tok = calls * 2500
    runaway = round((fresh_in / 1e6) * in_m + (cached_in / 1e6) * cached_m + (out_tok / 1e6) * out_m, 2)
    saved = round(max(0.0, runaway - cap_usd), 2)
    return label, runaway, saved


def main() -> int:
    scan_path = Path(os.environ.get("ACG_SCAN_PATH", ".")).resolve()
    fail_on_secrets = os.environ.get("ACG_FAIL_ON_SECRETS", "true").strip().lower() in ("1", "true", "yes")
    model_key = os.environ.get("ACG_MODEL", "claude-opus-4-1").strip().lower()
    try:
        cap_usd = max(1.0, float(os.environ.get("ACG_MAX_USD", "25")))
    except ValueError:
        cap_usd = 25.0

    files_scanned, findings = scan_directory(scan_path)
    label, runaway_usd, saved_usd = simulate_runaway(model_key, cap_usd)

    print(f"AgentCost Guard CI Gate: scanned {files_scanned} file(s), found {len(findings)} potential secret leak(s).")
    for f in findings[:50]:
        print(f"::warning file={f['file']},line={f['line']}::Potential {f['rule']} detected by AgentCost Guard")
    print(f"Burn Simulation ({label}, 24h runaway): unprotected=${runaway_usd:,.2f} | cap=${cap_usd:,.2f} | saved=${saved_usd:,.2f}")

    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as fh:
            fh.write(f"secrets_found={len(findings)}\n")
            fh.write(f"runaway_usd={runaway_usd:.2f}\n")
            fh.write(f"saved_usd={saved_usd:.2f}\n")

    gh_sum = os.environ.get("GITHUB_STEP_SUMMARY")
    if gh_sum:
        status_txt = "PASS (0 leaks)" if not findings else f"ALERT ({len(findings)} potential leak(s))"
        rows = "\n".join(f"| `{f['file']}` | `{f['line']}` | `{f['rule']}` |" for f in findings[:25])
        summary_md = (
            f"### AgentCost Guard — AI Secret & Budget CI Gate ({status_txt})\n\n"
            f"| Metric | Value |\n|---|---|\n"
            f"| Files Scanned | `{files_scanned}` |\n"
            f"| Potential Secret Leaks | `{len(findings)}` |\n"
            f"| Simulated 24h Runaway Spend ({label}) | `${runaway_usd:,.2f}` |\n"
            f"| Protected Budget Cap (`--max-usd`) | `${cap_usd:,.2f}` (saves `${saved_usd:,.2f}`) |\n\n"
        )
        if rows:
            summary_md += "| File | Line | Rule |\n|---|---:|---|\n" + rows + "\n\n"
        summary_md += (
            "Enforce live runtime hard USD caps & secret blocking locally (`MIT`) or with Team Cloud alerts: "
            "[guard.ii-x.com](https://guard.ii-x.com/?src=gh_action#pricing) | "
            "[VS Code Extension](https://marketplace.visualstudio.com/items?itemName=IIXLab.agentcost-guard)\n"
        )
        with open(gh_sum, "a", encoding="utf-8") as fh:
            fh.write(summary_md)

    if fail_on_secrets and findings:
        print(f"::error::AgentCost Guard blocked CI because {len(findings)} potential secret leak(s) were detected.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
