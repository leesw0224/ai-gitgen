import contextlib
import io
import json
import os
import subprocess
import tempfile
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path
from unittest import mock

from gitgen import GitGenError, ai_client, config, formatter, git_info, safety
from gitgen.cli import main
from tests.fake_server import Handler

KEY = "test-key-1234567890"


def answer(content, finish="stop"):
    text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
    return 200, json.dumps({"choices": [{"finish_reason": finish, "message": {"content": text}}]}).encode()


class RepoCase(unittest.TestCase):
    """임시 Git 저장소와 가짜 AI 서버에서 프로그램 전체를 실행한다."""

    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        old = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, old)
        env = {"AI_API_KEY": KEY, "AI_BASE_URL": f"http://127.0.0.1:{self.server.server_port}",
               "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        Handler.reply, Handler.requests = None, []
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "tester")
        self.git("config", "user.email", "tester@example.com")
        self.git("config", "core.autocrlf", "false")
        self.write("app.py", "print('hello')\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "init")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def prompt(self, i=-1):
        return Handler.requests[i][2]["messages"][1]["content"]


class FlowTest(RepoCase):
    def test_commit(self):
        self.write("app.py", "print('bye')\n")
        code, out, _ = self.run_cli("commit")
        self.assertEqual(code, 0)
        self.assertIn("1개 파일 변경 감지", out)
        self.assertIn("--- Commit Message ---\nfeat: ", out)
        self.assertIn("호출 횟수: 1회", out)
        self.assertIn("+print('bye')", self.prompt())
        path, headers, _ = Handler.requests[0]
        self.assertEqual(path, "/chat/completions")
        self.assertEqual(headers["Authorization"], f"Bearer {KEY}")
        self.assertNotIn(KEY, out)

    def test_pr(self):
        self.write("app.py", "print('bye')\n")
        code, out, _ = self.run_cli("pr", "--context", "인사말 변경 요청")
        self.assertEqual(code, 0)
        for part in ("현재 브랜치: main", "--- PR Title ---", "## Why\n- ", "## What\n- ", "## How to Test\n- "):
            self.assertIn(part, out)
        self.assertIn("인사말 변경 요청", self.prompt())

    def test_no_command_runs_both(self):
        self.write("app.py", "print('bye')\n")
        code, out, _ = self.run_cli()
        self.assertEqual((code, len(Handler.requests)), (0, 2))
        for part in ("--- 변경 요약 ---", "--- Commit Message ---", "--- PR Body ---", "호출 횟수: 2회"):
            self.assertIn(part, out)

    def test_options_with_one_or_two_hyphens(self):
        self.write("app.py", "print('bye')\n")
        for h in ("-", "--"):
            code, _, _ = self.run_cli("commit", f"{h}model", "m1", f"{h}temperature", "0.3",
                                      f"{h}max-tokens", "500", f"{h}safe-mode")
            self.assertEqual(code, 0)
            sent = Handler.requests[-1][2]
            self.assertEqual((sent["model"], sent["temperature"], sent["max_tokens"]), ("m1", 0.3, 500))

    def test_bad_option_values(self):
        for args in (("commit", "--temperature", "3"), ("commit", "--max-tokens", "0")):
            with self.assertRaises(SystemExit) as e:
                self.run_cli(*args)
            self.assertEqual(e.exception.code, 2)

    def test_no_changes_needs_no_key(self):
        del os.environ["AI_API_KEY"]
        code, out, _ = self.run_cli("commit")
        self.assertEqual((code, Handler.requests), (0, []))
        self.assertIn("변경 사항이 없습니다", out)

    def test_missing_key(self):
        del os.environ["AI_API_KEY"]
        self.write("app.py", "x\n")
        code, _, err = self.run_cli("commit")
        self.assertEqual((code, Handler.requests), (1, []))
        self.assertIn("AI_API_KEY 환경변수가 설정되지 않았습니다", err)

    def test_korean_key(self):
        os.environ["AI_API_KEY"] = "여기에키"
        self.write("app.py", "x\n")
        self.assertEqual(self.run_cli("commit")[0], 1)

    def test_not_a_repo_root(self):
        self.write("sub/a.txt", "a\n")
        os.chdir(self.root / "sub")
        code, _, err = self.run_cli("commit")
        self.assertEqual(code, 1)
        self.assertIn("최상위 폴더가 아닙니다", err)
        os.chdir(self.root)

    def test_dry_run_does_not_call(self):
        del os.environ["AI_API_KEY"]
        self.write("app.py", "x\n")
        code, out, _ = self.run_cli("commit", "--dry-run")
        self.assertEqual((code, Handler.requests), (0, []))
        self.assertIn("AI에 보낼 내용", out)
        self.assertIn("호출 횟수: 0회", out)


class GitTest(RepoCase):
    def test_staged_unstaged_new_deleted_renamed_korean(self):
        self.write("old.txt", "같은 내용\n" * 5)
        self.write("gone.txt", "x\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "more")
        self.git("mv", "old.txt", "새 이름.txt")
        self.git("rm", "-q", "gone.txt")
        self.write("app.py", "changed\n")
        self.write("새 폴더/메모 1.md", "새 글\n")
        c = git_info.collect(self.root)
        self.assertEqual({(f.status, f.path) for f in c.files},
                         {("R", "새 이름.txt"), ("D", "gone.txt"), ("M", "app.py"), ("??", "새 폴더/메모 1.md")})
        self.assertEqual({d.paths[-1] for d in c.diffs}, {f.path for f in c.files})
        self.assertIn("+새 글", "".join(d.text for d in c.diffs))

    def test_before_first_commit(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            subprocess.run(["git", "init", "-q", "-b", "start"], cwd=root, check=True)
            (root / "a.txt").write_text("staged\n")
            subprocess.run(["git", "add", "a.txt"], cwd=root, check=True, capture_output=True)
            (root / "b.txt").write_text("new\n")
            c = git_info.collect(root)
            self.assertEqual(c.branch, "start")
            self.assertEqual({x.paths[-1] for x in c.diffs}, {"a.txt", "b.txt"})

    def test_pr_base_reads_committed_changes(self):
        self.git("switch", "-q", "-c", "feature")
        self.write("app.py", "committed change\n")
        self.git("commit", "-qam", "change")
        _, out, _ = self.run_cli("pr")
        self.assertIn("--base main", out)
        code, out, _ = self.run_cli("pr", "--base", "main")
        self.assertEqual(code, 0)
        self.assertIn("+committed change", self.prompt())
        code, _, err = self.run_cli("pr", "--base", "없는브랜치")
        self.assertEqual(code, 1)
        self.assertIn("git diff 실행 실패", err)

    def test_binary_file_name(self):
        (self.root / "a b.bin").write_bytes(b"\0\1\2")
        self.assertEqual(git_info.collect(self.root).diffs[0].paths, ["a b.bin"])


class ApiErrorTest(RepoCase):
    def check(self, reply, expected):
        self.write("app.py", "x\n")
        Handler.reply = reply
        code, out, err = self.run_cli("commit")
        self.assertEqual(code, 1)
        self.assertIn(expected, err)
        self.assertNotIn(KEY, out + err)
        self.assertEqual(len(Handler.requests), 1)

    def test_invalid_key_as_gemini_sends_it(self):
        self.check((400, b'[{"error": {"code": 400, "message": "Please pass a valid API key"}}]'), "인증 실패")

    def test_401_hides_key(self):
        self.check((401, json.dumps({"error": {"message": f"bad {KEY}"}}).encode()), "인증 실패")

    def test_404(self):
        self.check((404, b"{}"), "모델 이름")

    def test_429(self):
        self.check((429, b"{}"), "요청 한도")

    def test_503(self):
        self.check((503, b"busy"), "AI 서버")

    def test_not_json(self):
        self.check((200, b"<html>"), "응답 형식")

    def test_cut_answer(self):
        self.check(answer("{", "length"), "--max-tokens")

    def test_empty_answer(self):
        self.check(answer(""), "빈 답변")

    def test_network(self):
        self.write("app.py", "x\n")
        os.environ["AI_BASE_URL"] = "http://127.0.0.1:1"
        self.assertIn("네트워크 오류", self.run_cli("commit")[2])

    def test_plain_http_is_refused(self):
        with mock.patch.dict(os.environ, {"AI_BASE_URL": "http://example.com"}):
            with self.assertRaises(GitGenError):
                ai_client.endpoint()


class SafetyTest(RepoCase):
    SECRETS = ["sk-" + "a" * 24, "AIza" + "B" * 35, "ghp_" + "c" * 36, "AKIA" + "D" * 16,
               "kim@example.com", "010-1234-5678", "900101-1234567", "hunter2-pass", "dbpass99"]

    def leak(self):
        s = self.SECRETS
        self.write("conf.py", f'A = "{s[0]}"\nB = "{s[1]}"\nC = "{s[2]}"\nD = "{s[3]}"\n# {s[4]} {s[5]} {s[6]}\n'
                              f'db_password = "{s[7]}"\nurl = "postgres://me:{s[8]}@host/db"\n'
                              "-----BEGIN PRIVATE KEY-----\nMIIsecretline\n-----END PRIVATE KEY-----\n")

    def test_on_masks_and_off_does_not(self):
        self.leak()
        self.run_cli("commit")
        for s in self.SECRETS + ["MIIsecretline"]:
            self.assertNotIn(s, self.prompt())
        self.assertIn('db_password = [MASKED]', self.prompt())
        _, out, _ = self.run_cli("commit", "--no-safe-mode")
        self.assertIn("안전 모드 OFF", out)
        for s in self.SECRETS:
            self.assertIn(s, self.prompt())

    def test_ordinary_code_is_kept(self):
        for line in ("max_tokens = 100000", "key = os.environ['AI_API_KEY']", "token = make_token(user)", "a = 12345678901"):
            self.assertEqual(safety.mask(line, safety.SafePolicy()), line)

    def test_private_key_cut_in_diff(self):
        text = "+-----BEGIN RSA PRIVATE KEY-----\n+MIIabc\n+MIIdef"
        self.assertNotIn("MII", safety.mask(text, safety.SafePolicy()))

    def test_env_file_is_never_sent(self):
        self.write(".env", "PLAIN=mysecretvalue\n")
        self.write("tracked.pem", "first\n")
        self.write("moved.pem", "same line\n" * 20)
        self.git("add", ".")
        self.git("reset", "-q", ".env")
        self.git("commit", "-qm", "pem")
        self.write("tracked.pem", "pemvalue\n")
        self.git("mv", "moved.pem", "plain.txt")
        self.write("plain.txt", "same line\n" * 20 + "pemvalue\n")
        for extra in ((), ("--no-safe-mode",)):
            self.run_cli("commit", *extra)
            self.assertNotIn("mysecretvalue", self.prompt())
            self.assertNotIn("pemvalue", self.prompt())

    def test_context_and_branch_are_masked(self):
        self.write("app.py", "x\n")
        self.run_cli("commit", "--context", "문의: kim@example.com")
        self.assertNotIn("kim@example.com", self.prompt())

    def test_limits(self):
        for i in range(12):
            self.write(f"f{i:02}.txt", "line\n" * 100)
        _, out, _ = self.run_cli("commit")
        self.assertIn("파일 10개, 200줄", out)
        self.assertIn("f11.txt (파일 10개 초과)", out)
        _, out, _ = self.run_cli("commit", "--max-files", "2", "--max-lines", "30")
        self.assertIn("파일 2개, 30줄", out)

    def test_share_lines(self):
        self.assertEqual(safety.share_lines([300, 10, 300], 200), [95, 10, 95])
        self.assertEqual(safety.share_lines([], 200), [])


class FormatTest(unittest.TestCase):
    c = config.Convention()

    def test_code_fence_and_multiline_title(self):
        title, body, w = formatter.format_commit(
            '```json\n{"title": "fix: 오류\\n수정", "body": ["- app.py 수정"]}\n```', self.c, [])
        self.assertEqual((title, body, w), ("fix: 오류 수정", "- app.py 수정", []))

    def test_title_limits(self):
        long = json.dumps({"title": "feat: " + "긴 제목 " * 40, "body": ["a"], "sections": {}})
        title, _, w = formatter.format_commit(long, self.c, [])
        self.assertLessEqual(len(title), 72)
        self.assertTrue(any("줄였습니다" in x for x in w))
        self.assertLessEqual(len(formatter.format_pr(long, self.c)[0]), 80)
        for n in range(60, 100):
            self.assertLessEqual(len(formatter.shorten("가" * n, 72)), 72)

    def test_empty_body_uses_file_names(self):
        _, body, _ = formatter.format_commit('{"title": "fix: a", "body": []}', self.c, ["a.py", "b.py"])
        self.assertEqual(body, "- a.py 변경\n- b.py 변경")

    def test_missing_pr_section(self):
        _, body, w = formatter.format_pr('{"title": "fix: a", "sections": {"why": "이유"}}', self.c)
        self.assertIn("## Why\n- 이유", body)
        self.assertIn("## How to Test\n- (작성 필요)", body)
        self.assertEqual(len(w), 2)

    def test_bad_answers(self):
        for text in ("죄송합니다", '{"title": ""}', '{"title": 3}', "{}"):
            with self.assertRaises(GitGenError):
                formatter.parse(text)


class ConventionTest(RepoCase):
    def test_changes_prompt_output_and_limits(self):
        self.write(".ai-gitgen.json", json.dumps({
            "convention": {"types": [], "rules": ["명사로 끝냅니다."], "extra_sections": ["Checklist"]},
            "safe_mode": {"max_lines": 5, "mask_patterns": {"사번": r"EMP-\d+"}}}))
        self.write("app.py", "EMP-123\n")
        _, out, _ = self.run_cli("all")
        self.assertIn("--- Commit Message ---\n나눗셈", out)
        self.assertIn("## Checklist\n- ", out)
        self.assertIn("명사로 끝냅니다.", self.prompt())
        self.assertNotIn("EMP-123", self.prompt())

    def test_title_rules(self):
        w = []
        self.assertEqual(formatter.fix_title("feat(app): 추가", 72, config.Convention(scope="none"), w), "feat: 추가")
        formatter.fix_title("feat: 추가", 72, config.Convention(scope="required"), w)
        formatter.fix_title("추가", 72, config.Convention(), w)
        self.assertEqual(len(w), 3)

    def test_example_file_loads(self):
        example = Path(__file__).parent.parent / "examples" / "budget-app.json"
        self.assertEqual(config.load(self.root, str(example))[1].max_files, 5)

    def test_bad_files(self):
        for text in ("{", "[]", '{"oops": 1}', '{"convention": {"types": "feat"}}', '{"convention": {"scope": "x"}}',
                     '{"safe_mode": {"max_lines": 0}}', '{"safe_mode": {"mask_patterns": {"a": "("}}}',
                     '{"safe_mode": {"mask_patterns": {"a": ".*"}}}'):
            self.write(".ai-gitgen.json", text)
            with self.subTest(text), self.assertRaises(GitGenError):
                config.load(self.root, None)


if __name__ == "__main__":
    unittest.main()
