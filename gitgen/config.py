"""팀 컨벤션 파일(.ai-gitgen.json)을 읽고 검사한다."""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import GitGenError
from .safety import SafePolicy

DEFAULT_FILE = ".ai-gitgen.json"
REQUIRED_SECTIONS = ["Why", "What", "How to Test"]


@dataclass
class Convention:
    types: list[str] = field(default_factory=lambda: [
        "feat", "fix", "docs", "refactor", "test", "style", "chore"])  # 빈 목록이면 접두어를 쓰지 않는다
    scope: str = "optional"  # optional | required | none
    rules: list[str] = field(default_factory=list)
    extra_sections: list[str] = field(default_factory=list)

    @property
    def sections(self) -> list[str]:
        return REQUIRED_SECTIONS + self.extra_sections


def _strings(data: dict, key: str, default: list[str]) -> list[str]:
    value = data.get(key, default)
    if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
        raise GitGenError(f"컨벤션 파일의 {key}는 문자열 목록이어야 합니다.")
    return value


def _positive(data: dict, key: str, default: int) -> int:
    value = data.get(key, default)
    if type(value) is not int or value < 1:
        raise GitGenError(f"컨벤션 파일의 {key}는 1 이상의 정수여야 합니다.")
    return value


def _known(data: object, name: str, keys: set[str]) -> dict:
    if not isinstance(data, dict):
        raise GitGenError(f"컨벤션 파일의 {name}은(는) {{ }} 형태여야 합니다.")
    if unknown := set(data) - keys:
        raise GitGenError(f"컨벤션 파일에 모르는 항목이 있습니다: {', '.join(sorted(unknown))}")
    return data


def load(root: Path, chosen: str | None) -> tuple[Convention, SafePolicy, Path | None]:
    path = Path(chosen) if chosen else root / DEFAULT_FILE
    if not chosen and not path.exists():
        return Convention(), SafePolicy(), None
    try:
        # 메모장이 붙이는 BOM도 읽는다.
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as e:
        raise GitGenError(f"컨벤션 파일을 읽을 수 없습니다: {path} ({e.strerror})") from None
    except ValueError as e:
        raise GitGenError(f"컨벤션 파일이 올바른 JSON이 아닙니다: {path} ({e})") from None

    data = _known(raw, "전체 내용", {"convention", "safe_mode"})
    c = _known(data.get("convention", {}), "convention", {"types", "scope", "rules", "extra_sections"})
    s = _known(data.get("safe_mode", {}), "safe_mode", {"max_files", "max_lines", "mask_patterns", "exclude"})

    base = Convention()
    convention = Convention(_strings(c, "types", base.types), c.get("scope", base.scope),
                            _strings(c, "rules", []), _strings(c, "extra_sections", []))
    if convention.scope not in ("optional", "required", "none"):
        raise GitGenError("컨벤션 파일의 scope는 optional, required, none 중 하나여야 합니다.")

    patterns = s.get("mask_patterns", {})
    if not isinstance(patterns, dict):
        raise GitGenError('컨벤션 파일의 mask_patterns는 {"이름": "정규표현식"} 형태여야 합니다.')
    for name, regex in patterns.items():
        try:
            empty = re.compile(regex).search("")
        except (re.error, TypeError) as e:
            raise GitGenError(f"마스킹 규칙 '{name}'의 정규표현식이 잘못되었습니다: {e}") from None
        if empty:
            raise GitGenError(f"마스킹 규칙 '{name}'은 빈 글자에도 맞아 사용할 수 없습니다.")
    policy = SafePolicy(max_files=_positive(s, "max_files", 10), max_lines=_positive(s, "max_lines", 200),
                        extra_patterns=list(patterns.items()), exclude=_strings(s, "exclude", []))
    return convention, policy, path
