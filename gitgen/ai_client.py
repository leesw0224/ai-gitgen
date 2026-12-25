"""AI API를 REST 방식으로 한 번 호출한다. 자동 재시도는 하지 않는다."""
import http.client
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from . import GitGenError

DEFAULT_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_MODEL = "gemini-3.1-flash-lite"
KEY_NAME = "AI_API_KEY"
TIMEOUT = 60


@dataclass
class Reply:
    text: str
    input_tokens: int | None
    output_tokens: int | None


def read_key() -> str:
    key = os.environ.get(KEY_NAME, "").strip()
    if not key:
        raise GitGenError(
            f"{KEY_NAME} 환경변수가 설정되지 않았습니다.\n"
            f'  PowerShell 예)  $env:{KEY_NAME}="YOUR_KEY"\n'
            f'  macOS/Linux 예) export {KEY_NAME}="YOUR_KEY"')
    if not key.isascii() or any(c.isspace() for c in key):
        raise GitGenError(f"{KEY_NAME} 값에 한글이나 공백이 있습니다. 발급받은 키만 그대로 넣어 주세요.")
    return key


def endpoint() -> str:
    url = os.environ.get("AI_BASE_URL", "").strip() or DEFAULT_URL
    parsed = urllib.parse.urlparse(url)
    local = parsed.hostname in ("localhost", "127.0.0.1")
    if not parsed.hostname or not (parsed.scheme == "https" or (parsed.scheme == "http" and local)):
        raise GitGenError("AI_BASE_URL은 https:// 주소여야 합니다. 키가 암호화 없이 전송되는 것을 막기 위해서입니다.")
    return url.rstrip("/") + "/chat/completions"


def _server_message(body: bytes) -> str:
    try:
        data = json.loads(body)
        data = data[0] if isinstance(data, list) else data  # Gemini는 오류를 목록으로 감싸 보내기도 한다
        return str(data["error"]["message"])[:300]
    except (ValueError, KeyError, IndexError, TypeError):
        return body.decode("utf-8", "replace").strip()[:300]


def _http_error(status: int, message: str, model: str) -> str:
    if status in (401, 403) or (status == 400 and "api key" in message.lower()):
        cause = f"인증 실패입니다. {KEY_NAME} 값과 키의 권한을 확인해 주세요."
    elif status == 404:
        cause = f"모델이나 주소를 찾을 수 없습니다. 모델 이름을 확인해 주세요: {model}"
    elif status == 429:
        cause = "요청 한도를 넘었습니다. 잠시 뒤 다시 실행하거나 사용량을 확인해 주세요."
    elif status >= 500:
        cause = "AI 서버에 문제가 있습니다. 잠시 뒤 다시 실행해 주세요."
    else:
        cause = "요청 내용이 거부되었습니다. 모델과 옵션 값을 확인해 주세요."
    return f"AI API 호출 실패(HTTP {status}): {cause}\n  서버 메시지: {message}"


def call(messages: list[dict], model: str, temperature: float, max_tokens: int) -> Reply:
    key = read_key()
    request = urllib.request.Request(
        endpoint(), method="POST",
        data=json.dumps({"model": model, "messages": messages, "temperature": temperature,
                         "max_tokens": max_tokens}).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            body = response.read()
    except urllib.error.HTTPError as e:  # URLError의 하위 클래스라 먼저 잡는다
        message = _server_message(e.read()).replace(key, "[MASKED]")
        raise GitGenError(_http_error(e.code, message, model)) from None
    except TimeoutError:
        raise GitGenError(f"AI API 호출 실패: {TIMEOUT}초 안에 응답이 없습니다.") from None
    except urllib.error.URLError as e:
        raise GitGenError(f"AI API 호출 실패(네트워크 오류): 인터넷 연결과 주소를 확인해 주세요. ({e.reason})") from None
    except (OSError, http.client.HTTPException) as e:
        raise GitGenError(f"AI API 호출 실패(연결이 중간에 끊김): {type(e).__name__}") from None

    try:
        data = json.loads(body)
        choice = data["choices"][0]
        text = choice["message"].get("content") or ""
        usage = data.get("usage") or {}
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise GitGenError("AI 응답 형식을 이해할 수 없습니다. AI_BASE_URL이 올바른지 확인해 주세요.") from None
    if choice.get("finish_reason") == "length":
        raise GitGenError(f"답변이 최대 길이에서 잘렸습니다. --max-tokens를 {max_tokens}보다 크게 지정해 주세요.")
    if not text.strip():
        raise GitGenError(f"AI가 빈 답변을 보냈습니다. (종료 이유: {choice.get('finish_reason')})")
    return Reply(text, usage.get("prompt_tokens"), usage.get("completion_tokens"))
