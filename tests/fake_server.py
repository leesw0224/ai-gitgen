"""인터넷과 API Key 없이 흐름을 확인하는 가짜 AI 서버. 답변은 아래에 미리 적어 둔 문장이다.

사용: python tests/fake_server.py [포트]  → AI_BASE_URL=http://127.0.0.1:포트
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

COMMIT = {"title": "feat: 나눗셈 함수와 0 나누기 처리 추가",
          "body": ["calc.py에 divide 함수를 추가하고 0으로 나누면 안내 메시지를 내도록 처리",
                   "test_calc.py에 정상 나눗셈과 0 나누기 테스트 추가"]}
PR = {"title": "feat: 계산기에 나눗셈 기능 추가",
      "sections": {"Why": ["계산기에 나눗셈이 없어 사용자가 직접 계산해야 했습니다."],
                   "What": ["calc.py에 divide 함수 추가", "0으로 나눌 때 ValueError로 안내"],
                   "How to Test": ["python -m unittest 실행 후 OK가 나오는지 확인"],
                   "Checklist": ["0으로 나누는 경우를 확인했는지 검토"]}}


class Handler(BaseHTTPRequestHandler):
    reply = None  # 테스트에서 (상태 코드, 본문)을 넣어 원하는 응답을 만든다
    requests: list = []

    def do_POST(self):
        sent = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).requests.append((self.path, dict(self.headers), sent))
        if self.reply:
            status, body = self.reply
        else:
            answer = PR if "Pull Request" in sent["messages"][1]["content"] else COMMIT
            status, body = 200, json.dumps({
                "choices": [{"finish_reason": "stop",
                             "message": {"content": json.dumps(answer, ensure_ascii=False)}}]}).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"가짜 AI 서버 실행 중: http://127.0.0.1:{port} (끝내려면 Ctrl+C)")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
