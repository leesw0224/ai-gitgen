"""AI에 보내기 전에 민감정보를 가리고 전송량을 줄인다."""
import re
from dataclasses import dataclass, field
from fnmatch import fnmatch

# 안전 모드를 꺼도 내용을 보내지 않는 파일
SECRET_FILES = [".env", ".env.*", "*.env", "*.pem", "*.key", "*.p12", "*.pfx", "*.keystore",
                "id_rsa*", "id_ed25519*", "credentials*", "secrets.*"]
# 안전 모드에서 뺄, 길기만 하고 요약에 도움이 안 되는 파일
NOISE_FILES = ["*.lock", "package-lock.json", "*.min.js", "*.min.css"]

KEEP_NAME = r"\g<name>[MASKED]"
RULES: list[tuple[str, str, str]] = [
    ("비밀키", r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", "[MASKED]"),
    ("API Key", r"\b(?:sk-[\w-]{16,}|AIza[\w-]{20,}|AQ\.[\w-]{20,}|gh[pousr]_\w{20,}|github_pat_\w{20,}"
                r"|(?:AKIA|ASIA)[A-Z0-9]{16}|xox[abprs]-[\w-]{10,})", "[MASKED]"),
    ("JWT", r"\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]+", "[MASKED]"),
    ("Bearer 토큰", r"(?P<name>(?i:bearer)\s+)[\w.~+/=-]{12,}", KEEP_NAME),
    ("주소 속 비밀번호", r"(?P<name>\b[a-z][a-z0-9+]*://[^\s:/@]*:)[^\s@/]+(?=@)", KEEP_NAME),
    ("비밀값 대입",
     r"(?i)(?P<name>[\w-]*(?:api[_-]?key|secret|token(?!s)|passwd|password|비밀번호)[\w-]*[\"']?\s*[:=]\s*)"
     r"(?![\"']?\[MASKED\])(?:\"[^\"\n]{4,}\"|'[^'\n]{4,}'|[^\s\"'(),;]{6,}(?=[ \t\r]*$))", KEEP_NAME),
    ("이메일", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "[MASKED]"),
    ("주민등록번호", r"(?<![\w-])\d{6}-[1-8]\d{6}(?![\w-])", "[MASKED]"),
    ("전화번호", r"(?<![\w-])01[016789]-?\d{3,4}-?\d{4}(?![\w-])", "[MASKED]"),
]


@dataclass
class SafePolicy:
    enabled: bool = True
    max_files: int = 10
    max_lines: int = 200
    max_line_length: int = 500
    extra_patterns: list[tuple[str, str]] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)


@dataclass
class SafeResult:
    text: str
    sent_files: int
    sent_lines: int
    masked: dict[str, int]
    skipped: list[str]
    cut_lines: int


def matches(path: str, patterns: list[str]) -> bool:
    name = path.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return any(fnmatch(name, p.lower()) or fnmatch(path.lower(), p.lower()) for p in patterns)


def is_secret_file(path: str) -> bool:
    return matches(path, SECRET_FILES)


def mask(text: str, policy: SafePolicy, counts: dict[str, int] | None = None) -> str:
    if not policy.enabled:
        return text
    rules = RULES + [(name, regex, "[MASKED]") for name, regex in policy.extra_patterns]
    for name, regex, replacement in rules:
        text, n = re.subn(regex, replacement, text, flags=re.MULTILINE)
        if n and counts is not None:
            counts[name] = counts.get(name, 0) + n
    return text


def share_lines(sizes: list[int], limit: int) -> list[int]:
    """줄 한도를 나눈다. 작은 파일이 남긴 몫은 큰 파일에 준다."""
    quota = [0] * len(sizes)
    left = limit
    order = sorted(range(len(sizes)), key=lambda i: sizes[i])
    for done, i in enumerate(order):
        quota[i] = min(sizes[i], left // (len(sizes) - done))
        left -= quota[i]
    return quota


def prepare(diffs: list, policy: SafePolicy) -> SafeResult:
    """파일 제외 → 마스킹 → 줄 제한 순서로 적용한다. 자른 뒤 가리면 잘린 비밀키를 놓칠 수 있다."""
    counts: dict[str, int] = {}
    skipped, kept = [], []
    for d in diffs:
        path = d.paths[-1]
        if any(is_secret_file(p) for p in d.paths):
            skipped.append(f"{path} (민감 파일)")
        elif policy.enabled and matches(path, NOISE_FILES + policy.exclude):
            skipped.append(f"{path} (제외 목록)")
        elif policy.enabled and len(kept) >= policy.max_files:
            skipped.append(f"{path} (파일 {policy.max_files}개 초과)")
        else:
            kept.append(mask(d.text, policy, counts).splitlines())
    if not policy.enabled:
        lines = [line for chunk in kept for line in chunk]
        return SafeResult("\n".join(lines), len(kept), len(lines), counts, skipped, 0)

    out, sent, cut = [], 0, 0
    for chunk, quota in zip(kept, share_lines([len(c) for c in kept], policy.max_lines)):
        for line in chunk[:quota]:
            out.append(line if len(line) <= policy.max_line_length
                       else line[:policy.max_line_length] + " [긴 줄 생략]")
        sent += quota
        if len(chunk) > quota:
            cut += len(chunk) - quota
            out.append(f"[이 파일의 나머지 {len(chunk) - quota}줄 생략]")
    return SafeResult("\n".join(out), len(kept), sent, counts, skipped, cut)
