"""AI 답변을 검사하고, 규칙에 맞게 후처리한다. 다시 호출하지 않으므로 비용이 늘지 않는다."""
import json
import re

from . import GitGenError
from .config import Convention

COMMIT_RECOMMENDED = 50
COMMIT_MAX = 72
PR_MAX = 80
PREFIX = re.compile(r"^(?P<type>[A-Za-z]+)(?:\((?P<scope>[^)]+)\))?!?:\s*")


def parse(text: str) -> dict:
    """코드 블록이나 앞뒤 설명이 붙어 있어도 JSON 객체 부분만 읽는다."""
    try:
        data = json.loads(text[text.index("{"):text.rindex("}") + 1])
    except ValueError:
        raise GitGenError(f"AI 답변이 JSON 형식이 아닙니다. 다시 실행해 주세요.\n  받은 답변: {text[:300]}") from None
    if not isinstance(data.get("title"), str) or not data["title"].strip():
        raise GitGenError("AI 답변에 제목이 없습니다. 다시 실행해 주세요.")
    return data


def one_line(value: object) -> str:
    return " ".join(str(value).split())


def bullets(value: object) -> list[str]:
    items = value.splitlines() if isinstance(value, str) else value if isinstance(value, list) else []
    cleaned = [re.sub(r"^(?:[-*•]|#+)\s+", "", one_line(i)) for i in items if isinstance(i, str)]
    return [c for c in cleaned if c]


def shorten(title: str, limit: int) -> str:
    if len(title) <= limit:
        return title
    cut = title[:limit - 1]
    if not title[limit - 1].isspace() and " " in cut[limit // 2:]:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,.") + "…"


def fix_title(raw: str, limit: int, c: Convention, warnings: list[str]) -> str:
    title = one_line(raw)
    found = PREFIX.match(title)
    if not c.types:
        if found:
            title = title[found.end():]
            warnings.append("컨벤션에 따라 제목의 접두어를 뺐습니다.")
    elif not found or found["type"] not in c.types:
        warnings.append(f"제목이 정해진 타입으로 시작하지 않습니다. 사용할 타입: {', '.join(c.types)}")
    elif c.scope == "required" and not found["scope"]:
        warnings.append("제목에 범위가 없습니다. 예: feat(login): 제목")
    elif c.scope == "none" and found["scope"]:
        title = f"{found['type']}: {title[found.end():]}"
        warnings.append("컨벤션에 따라 제목의 범위를 뺐습니다.")
    if len(title) > limit:
        warnings.append(f"제목이 {len(title)}자라 {limit}자 이내로 줄였습니다. 문장이 자연스러운지 확인해 주세요.")
        title = shorten(title, limit)
    return title


def format_commit(text: str, c: Convention, files: list[str]) -> tuple[str, str, list[str]]:
    data, warnings = parse(text), []
    title = fix_title(data["title"], COMMIT_MAX, c, warnings)
    if len(title) > COMMIT_RECOMMENDED:
        warnings.append(f"제목이 {len(title)}자입니다. {COMMIT_RECOMMENDED}자 이내를 권장합니다.")
    body = bullets(data.get("body"))
    if not body:
        body = [f"{f} 변경" for f in files[:3]]
        warnings.append("AI가 본문을 비워 두어 변경 파일 이름으로 채웠습니다.")
    return title, "\n".join(f"- {b}" for b in body), warnings


def format_pr(text: str, c: Convention) -> tuple[str, str, list[str]]:
    data, warnings = parse(text), []
    title = fix_title(data["title"], PR_MAX, c, warnings)
    sections = data.get("sections")
    given = {str(k).strip().lower(): v for k, v in sections.items()} if isinstance(sections, dict) else {}
    blocks = []
    for name in c.sections:
        items = bullets(given.get(name.lower()))
        if not items:
            items = ["(작성 필요)"]
            warnings.append(f"{name} 섹션이 비어 있습니다. 직접 작성해 주세요.")
        blocks.append(f"## {name}\n" + "\n".join(f"- {i}" for i in items))
    return title, "\n\n".join(blocks), warnings
