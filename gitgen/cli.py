"""명령과 옵션을 읽고 전체 흐름을 실행한다."""
import argparse
import sys
from pathlib import Path

from . import GitGenError, ai_client, config, formatter, git_info, prompts, safety

COMMANDS = ("commit", "pr", "all")


def temperature(text: str) -> float:
    value = float(text)
    if not 0 <= value <= 2:
        raise argparse.ArgumentTypeError("0 이상 2 이하로 입력해 주세요.")
    return value


def positive(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("1 이상의 정수를 입력해 주세요.")
    return value


def build_parser() -> argparse.ArgumentParser:
    shared = argparse.ArgumentParser(add_help=False, allow_abbrev=False)

    def option(name: str, **kwargs) -> None:
        shared.add_argument(f"--{name}", f"-{name}", **kwargs)  # 하이픈 하나와 둘을 모두 받는다

    option("model", default=ai_client.DEFAULT_MODEL, help="AI 모델 (기본: %(default)s)")
    option("temperature", type=temperature, default=1.0, help="표현의 다양성 0~2 (기본: %(default)s)")
    option("max-tokens", type=positive, default=2048, help="답변 최대 토큰 (기본: %(default)s)")
    option("context", default="", metavar="TEXT", help="변경 이유나 요구사항. AI가 Why를 쓸 때 참고한다")
    option("convention", metavar="FILE", help=f"컨벤션 파일 (기본: 현재 폴더의 {config.DEFAULT_FILE})")
    option("safe-mode", dest="safe", action="store_true", default=True, help="마스킹과 전송량 제한 사용 (기본값)")
    option("no-safe-mode", dest="safe", action="store_false", help="마스킹과 전송량 제한 끄기")
    option("max-files", type=positive, help="안전 모드에서 보낼 최대 파일 수 (기본: 10)")
    option("max-lines", type=positive, help="안전 모드에서 보낼 최대 diff 줄 수 (기본: 200)")
    option("dry-run", action="store_true", help="AI를 호출하지 않고 보낼 내용만 출력")

    parser = argparse.ArgumentParser(
        prog="main.py", allow_abbrev=False, description="Git 변경 사항으로 커밋 메시지와 PR 초안을 만듭니다.",
        epilog="명령을 생략하면 all을 실행합니다. 옵션은 명령 뒤에 씁니다.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("commit", parents=[shared], allow_abbrev=False, help="커밋 메시지 생성 (AI 1회 호출)")
    pr = sub.add_parser("pr", parents=[shared], allow_abbrev=False, help="PR 제목/본문 생성 (AI 1회 호출)")
    pr.add_argument("--base", "-base", metavar="BRANCH", help="이미 커밋한 변경을 이 브랜치와 비교. 예: --base main")
    sub.add_parser("all", parents=[shared], allow_abbrev=False, help="커밋 메시지와 PR 초안을 함께 생성 (AI 2회 호출)")
    return parser


def info(text: str) -> None:
    print(f"[INFO] {text}", flush=True)


def print_summary(changes: git_info.Changes, safe: safety.SafeResult, policy: safety.SafePolicy) -> None:
    print("\n--- 변경 요약 ---")
    for f in changes.files:
        print(f"{f.status:<2} {f.path}")
    print("-----------------\n")
    for note in changes.notes:
        info(note)
    if policy.enabled:
        info(f"안전 모드 ON: 최대 {policy.max_files}개 파일, {policy.max_lines}줄")
        info("마스킹: " + (", ".join(f"{k} {n}건" for k, n in safe.masked.items()) or "0건"))
    else:
        print("[WARN] 안전 모드 OFF: 민감정보를 가리지 않고 diff 전체를 보냅니다.")
    info(f"전송할 diff: 파일 {safe.sent_files}개, {safe.sent_lines}줄 (생략 {safe.cut_lines}줄)")
    for path in safe.skipped:
        info(f"전송 제외: {path}")


def print_result(kind: str, title: str, body: str, warnings: list[str]) -> None:
    if kind == "commit":
        print(f"\n--- Commit Message ---\n{title}\n\n{body}\n----------------------")
    else:
        print(f"\n--- PR Title ---\n{title}\n--- PR Body ---\n{body}\n---------------")
    for w in warnings:
        print(f"[WARN] {w}")


def run(args: argparse.Namespace) -> None:
    root = Path.cwd()
    convention, policy, used = config.load(root, args.convention)
    policy.enabled = args.safe
    policy.max_files = args.max_files or policy.max_files
    policy.max_lines = args.max_lines or policy.max_lines

    changes = git_info.collect(root, getattr(args, "base", None))
    if not changes.files:
        what = {"commit": "커밋 메시지를", "pr": "PR 초안을", "all": "초안을"}[args.command]
        info(f"변경 사항이 없습니다. {what} 생성하지 않고 종료합니다.")
        if args.command == "pr" and not args.base:
            info("이미 커밋했다면 비교할 브랜치를 지정해 주세요. 예: python main.py pr --base main")
        return
    if not args.dry_run:
        ai_client.read_key()  # 보낼 수 없는 상태라면 먼저 알린다

    info(f"현재 브랜치: {changes.branch}")
    info(f"Git status 수집 완료: {len(changes.files)}개 파일 변경 감지")
    info(f"Git diff 수집 완료: {changes.line_count}줄")
    if used:
        info(f"컨벤션 적용: {used.name}")
    safe = safety.prepare(changes.diffs, policy)
    print_summary(changes, safe, policy)

    names = [f.path for f in changes.files]
    listed = [f"{f.status} {f.path}" for f in changes.files[:50]]
    if len(names) > 50:
        listed.append(f"(그 외 {len(names) - 50}개)")
    listed = [safety.mask(line, policy) for line in listed]

    kinds = ["commit", "pr"] if args.command == "all" else [args.command]
    calls = 0
    for kind in kinds:
        messages = prompts.build(kind, convention, safety.mask(changes.branch, policy), listed,
                                 safe.text, safety.mask(args.context, policy))
        if args.dry_run:
            print(f"\n=== AI에 보낼 내용 ({kind}) ===")
            print("\n\n".join(f"[{m['role']}]\n{m['content']}" for m in messages))
            continue
        info(f"AI API 요청 중... (모델 {args.model}, temperature {args.temperature}, max_tokens {args.max_tokens})")
        calls += 1
        try:
            reply = ai_client.call(messages, args.model, args.temperature, args.max_tokens)
            if kind == "commit":
                title, body, warnings = formatter.format_commit(reply.text, convention, names)
            else:
                title, body, warnings = formatter.format_pr(reply.text, convention)
        except GitGenError:
            info(f"AI API 호출 횟수: {calls}회")
            raise
        if reply.input_tokens is not None:
            info(f"사용 토큰: 입력 {reply.input_tokens}, 출력 {reply.output_tokens}")
        print(f"[DONE] {'커밋 메시지' if kind == 'commit' else 'PR 초안'} 생성 완료")
        print_result(kind, title, body, warnings)
    print()
    info(f"AI API 호출 횟수: {calls}회")
    if calls:
        info("AI가 만든 초안입니다. 내용을 확인하고 고친 뒤 사용해 주세요.")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")  # 한글 Windows에서 표현 못 하는 글자로 멈추지 않게 한다
    argv = sys.argv[1:] if argv is None else argv
    if not argv or (argv[0].startswith("-") and argv[0] not in ("-h", "--help")):
        argv = ["all", *argv]
    args = build_parser().parse_args(argv)
    try:
        run(args)
    except GitGenError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n[INFO] 사용자가 중단했습니다.", file=sys.stderr)
        return 130
    return 0
