"""发布前审核：在 push 到公共仓库前拦截凭据、个人路径与超大文件。

用法：
    python scripts/prepublish_check.py            # 检查
    python scripts/prepublish_check.py --fix-note # 只打印建议

退出码：0 = 干净；1 = 有需要处理的问题。
"""

from __future__ import annotations

import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {
    ".git", "node_modules", ".venv", ".next", "__pycache__", ".pytest_cache",
    "dist", "build", ".wrangler", "data",
}
SKIP_SUFFIXES = {".pyc", ".db", ".sqlite", ".db-wal", ".db-shm", ".png", ".jpg", ".jpeg", ".ico", ".woff", ".woff2"}
SKIP_NAMES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "package.json"}
MAX_BYTES = 5 * 1024 * 1024
ENTROPY_MAX_BYTES = 400_000

SECRET_PATTERNS = [
    ("openai_key", re.compile(r"sk-[A-Za-z0-9_-]{20,}")),
    ("groq_key", re.compile(r"gsk_[A-Za-z0-9_]{10,}")),
    ("anthropic_key", re.compile(r"sk-ant-[A-Za-z0-9_-]{10,}")),
    ("github_token", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("github_pat", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("aws_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("google_key", re.compile(r"AIza[0-9A-Za-z_-]{30,}")),
    ("slack_token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("vercel_key", re.compile(r"vck_[A-Za-z0-9_]{10,}")),
    ("cloudflare_token", re.compile(r"(?i)CF_API_TOKEN[ \t]*=[ \t]*[^\s#]{20,}")),
    ("tinyfish_key", re.compile(r"(?i)TINYFISH_API_KEY[ \t]*=[ \t]*[^\s#]{10,}")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----")),
]
FAKE_KEY_MARKERS = ("test", "secret", "example", "fake", "dummy", "sample", "placeholder")

PERSONAL_PATH = re.compile(r"C:\\Users\\[A-Za-z0-9_.-]+", re.IGNORECASE)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
EMAIL_ALLOW = {"example.com", "example.org", "users.noreply.github.com"}

REQUIRED_IGNORES = [
    ".env", "local_config.json", "*.db", "node_modules/", ".next/", ".venv/", "__pycache__/",
]


def should_skip(path: Path) -> bool:
    return (
        any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts)
        or path.suffix.lower() in SKIP_SUFFIXES
        or path.name in SKIP_NAMES
or path.name.endswith(".lock")
    )


def entropy(value: str) -> float:
    if not value:
        return 0.0
    counts = Counter(value)
    return -sum((n / len(value)) * math.log2(n / len(value)) for n in counts.values())


def ignored_by(patterns: list[str], path: str) -> bool:
    from fnmatch import fnmatch

    name = Path(path).name
    for pattern in patterns:
        pat = pattern.strip()
        if not pat or pat.startswith("#") or pat.startswith("!"):
            continue
        base = pat.rstrip("/")
        if fnmatch(path, base) or fnmatch(path, base + "/*") or fnmatch(name, base):
            return True
        if "/" not in base and any(fnmatch(part, base) for part in Path(path).parts):
            return True
    return False


def main() -> int:
    findings: list[str] = []
    warnings: list[str] = []
    scanned = 0
    large: list[str] = []

    for path in ROOT.rglob("*"):
        if not path.is_file() or should_skip(path):
            continue
        scanned += 1
        try:
            size = path.stat().st_size
        except OSError:
            continue
        rel = str(path.relative_to(ROOT)).replace("\\", "/")
        if size > MAX_BYTES:
            large.append(f"{rel} ({size // 1024 // 1024} MB)")
        if size > 1_500_000:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        for name, pattern in SECRET_PATTERNS:
            for match in pattern.finditer(text):
                token = match.group(0)
                if rel.startswith("backend/tests/") and any(marker in token.lower() for marker in FAKE_KEY_MARKERS):
                    continue  # 测试里的假 Key
                findings.append(f"[SECRET:{name}] {rel}:{token[:12]}…")
        for match in PERSONAL_PATH.finditer(text):
            warnings.append(f"[PATH] {rel}: {match.group(0)}")
        for match in EMAIL.finditer(text):
            domain = match.group(0).split("@")[-1].lower()
            if domain not in EMAIL_ALLOW:
                warnings.append(f"[EMAIL] {rel}: {match.group(0)}")

        # 高熵长字符串（可能是没被正则覆盖的 key）；只在中小文件里查，避免锁文件噪音
        if size <= ENTROPY_MAX_BYTES:
            for token in re.findall(r"[A-Za-z0-9_\-\.]{32,}", text):
                if token.startswith(("http", "sha", "pack:")) or "/" in token:
                    continue
                if entropy(token) > 4.2 and any(c.isdigit() for c in token) and any(c.isalpha() for c in token):
                    warnings.append(f"[ENTROPY] {rel}: {token[:10]}…")

    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in REQUIRED_IGNORES:
        if pattern not in gitignore:
            findings.append(f"[GITIGNORE] 缺少 {pattern}")

    for rel in ["backend/.env", "backend/local_config.json", "backend/shuaxue.db"]:
        if (ROOT / rel).exists() and not ignored_by(gitignore.splitlines(), rel):
            findings.append(f"[GITIGNORE] 未忽略 {rel}")

    print(f"扫描文件：{scanned}")
    if findings:
        print(f"\n必须处理（{len(findings)}）：")
        for item in findings:
            print("  -", item)
    if warnings:
        print(f"\n建议检查（{len(warnings)}）：")
        for item in warnings[:80]:
            print("  -", item)
        if len(warnings) > 80:
            print(f"  … 还有 {len(warnings) - 80} 条")
    if large:
        print("\n大文件（>5MB，不能进 git 除非 Git LFS）：")
        for item in large:
            print("  -", item)
    if not findings and not large:
        print("\n结论：没有发现必须处理的凭据或忽略规则问题。")
        return 0
    print("\n结论：先处理上面的问题再 push。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
