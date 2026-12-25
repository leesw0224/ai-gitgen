"""git status와 git diff를 실행해 변경 사항을 모은다. 다른 Git 명령은 쓰지 않는다."""
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from . import GitGenError
from .safety import is_secret_file

DIFF = ["diff", "--no-color", "--no-ext-diff", "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/"]
MAX_UNTRACKED = 50
MAX_UNTRACKED_BYTES = 1_000_000


@dataclass
class Change:
    status: str  # M 수정, A 추가, D 삭제, R 이름 변경, ?? 새 파일
    path: str


@dataclass
class FileDiff:
    paths: list[str]  # 이름을 바꾼 파일은 [이전 이름, 새 이름]
    text: str


@dataclass
class Changes:
    branch: str
    files: list[Change]
    diffs: list[FileDiff]
    notes: list[str] = field(default_factory=list)

    @property
    def line_count(self) -> int:
        return sum(len(d.text.splitlines()) for d in self.diffs)


def run_git(root: Path, *args: str, ok: tuple[int, ...] = (0,)) -> str:
    try:
        done = subprocess.run(
            ["git", "-c", "core.quotepath=false", *args], cwd=root, capture_output=True,
            timeout=60, env={**os.environ, "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0"})
    except FileNotFoundError:
        raise GitGenError("git을 찾을 수 없습니다. Git을 설치한 뒤 터미널을 다시 열어 주세요.") from None
    except subprocess.TimeoutExpired:
        raise GitGenError("git 명령이 60초 안에 끝나지 않았습니다.") from None
    if done.returncode not in ok:
        reason = done.stderr.decode("utf-8", "replace").strip()
        raise GitGenError(f"git {args[0]} 실행 실패: {reason}")
    return done.stdout.decode("utf-8", "replace")


def parse_status(raw: str) -> tuple[str, bool, list[Change]]:
    """`git status --porcelain -b -z` 결과를 (브랜치, 첫 커밋 전인지, 파일 목록)으로 바꾼다."""
    items = iter(raw.split("\0"))
    head = next(items, "").removeprefix("## ")
    unborn = head.startswith("No commits yet on ")
    branch = head.removeprefix("No commits yet on ").split("...")[0]
    if head.startswith("HEAD (no branch)"):
        branch = "(브랜치 없음)"
    files = []
    for item in items:
        if not item:
            continue
        code, path = item[:2].strip(), item[3:]
        if "R" in code or "C" in code:
            next(items, None)  # 바로 뒤에 이전 이름이 한 칸 더 온다
        files.append(Change(code, path))
    return branch, unborn, files


def parse_name_status(raw: str) -> list[Change]:
    items = iter(raw.split("\0"))
    files = []
    for code in items:
        if not code:
            continue
        path = next(items, "")
        if code[0] in "RC":
            path = next(items, "")
        files.append(Change(code[0], path))
    return files


def split_diff(text: str) -> list[FileDiff]:
    """합쳐진 diff를 파일별로 나눈다. 본문 줄은 +, -, 공백으로 시작해 제목 줄과 섞이지 않는다."""
    result = []
    for chunk in re.split(r"(?m)^(?=diff --(?:git|cc|combined) )", text):
        if not chunk.startswith("diff --"):
            continue
        paths: list[str] = []
        for line in chunk.split("\n"):
            if line.startswith("@@"):
                break
            found = re.match(r'(?:--- "?a/|\+\+\+ "?b/|rename from "?|rename to "?)(.+?)"?\t?$', line)
            if found and found[1] not in paths:
                paths.append(found[1])
        if not paths:  # 바이너리나 권한만 바뀐 파일에는 ---/+++ 줄이 없다
            first = chunk.split("\n", 1)[0].rstrip('"')
            paths.append(re.split(r' "?b/|^diff --(?:cc|combined) ', first)[-1])
        result.append(FileDiff(paths, chunk))
    return result


def untracked_diffs(root: Path, files: list[Change], notes: list[str]) -> list[FileDiff]:
    """git diff에는 아직 add하지 않은 새 파일이 없으므로, 빈 파일과 비교해 내용을 얻는다."""
    new = [f.path for f in files if f.status == "??"]
    if len(new) > MAX_UNTRACKED:
        notes.append(f"새 파일이 {len(new)}개라 앞의 {MAX_UNTRACKED}개만 내용을 읽었습니다.")
    result = []
    for path in new[:MAX_UNTRACKED]:
        full = root / path
        if is_secret_file(path) or full.is_symlink() or not full.is_file():
            notes.append(f"내용을 읽지 않은 새 파일: {path}")
        elif full.stat().st_size > MAX_UNTRACKED_BYTES:
            notes.append(f"1MB가 넘어 내용을 읽지 않은 새 파일: {path}")
        else:
            # --no-index는 차이가 있으면 종료 코드 1을 돌려준다.
            result += split_diff(run_git(root, *DIFF, "--no-index", "--", "/dev/null", path, ok=(0, 1)))
    return result


def collect(root: Path, base: str | None = None) -> Changes:
    if not (root / ".git").exists():
        raise GitGenError("Git 저장소의 최상위 폴더가 아닙니다. .git 폴더가 있는 곳에서 실행해 주세요.")
    branch, unborn, files = parse_status(
        run_git(root, "status", "--porcelain=v1", "-b", "-z", "--untracked-files=all"))
    notes: list[str] = []
    if base:
        if base.startswith("-") or unborn:
            raise GitGenError(f"비교할 브랜치를 사용할 수 없습니다: {base}")
        if files:
            notes.append("아직 커밋하지 않은 변경은 --base 비교에 들어가지 않습니다.")
        span = f"{base}...HEAD"
        files = parse_name_status(run_git(root, *DIFF, "--name-status", "-z", span, "--"))
        diffs = split_diff(run_git(root, *DIFF, span, "--"))
    elif unborn:  # 첫 커밋 전에는 비교할 HEAD가 없다
        diffs = split_diff(run_git(root, *DIFF, "--cached") + run_git(root, *DIFF))
        diffs += untracked_diffs(root, files, notes)
    else:
        diffs = split_diff(run_git(root, *DIFF, "HEAD")) if files else []
        diffs += untracked_diffs(root, files, notes)
    return Changes(branch, files, diffs, notes)
