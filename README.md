# AI 커밋/PR 자동 생성기

`git status`와 `git diff` 결과를 AI에 보내 커밋 메시지와 Pull Request 초안을 만드는 터미널 프로그램입니다. Python 3.10 이상과 Git만 있으면 되고, 따로 설치할 라이브러리는 없습니다.

## 1. 설치와 API Key 설정

1. 이 저장소를 내려받습니다.

   ```bash
   git clone <이 저장소 주소>
   ```

2. [Google AI Studio](https://aistudio.google.com/apikey)에서 Gemini API Key를 만듭니다. 기본 모델에는 무료 등급이 있습니다.
3. 터미널에서 환경변수를 설정합니다. 이 설정은 터미널 창을 닫으면 사라집니다.

   ```powershell
   # Windows PowerShell
   $env:AI_API_KEY="YOUR_KEY"
   ```

   ```bash
   # macOS / Linux
   export AI_API_KEY="YOUR_KEY"
   ```

키는 환경변수에서만 읽습니다. 코드, README, 커밋에 적지 마세요.

## 2. 사용 방법

변경 사항이 있는 **Git 저장소의 최상위 폴더**(`.git`이 있는 폴더)에서 실행합니다. 다른 저장소에 쓸 때는 그 폴더로 이동한 다음 이 프로그램의 `main.py` 경로를 적습니다. 예: `python ../ai-gitgen/main.py commit`

| 하고 싶은 일 | 명령 | AI 호출 |
| --- | --- | --- |
| 커밋 메시지 만들기 | `python main.py commit` | 1회 |
| PR 제목/본문 만들기 | `python main.py pr` | 1회 |
| 이미 커밋한 브랜치의 PR 만들기 | `python main.py pr --base main` | 1회 |
| 변경 요약, 커밋, PR을 한 번에 | `python main.py` | 2회 |
| 보낼 내용만 미리 보기 | `python main.py commit --dry-run` | 0회 |

| 옵션 | 기본값 | 설명 |
| --- | --- | --- |
| `--model` | `gemini-3.1-flash-lite` | AI 모델 |
| `--temperature` | `1.0` | 표현의 다양성, 0~2 |
| `--max-tokens` | `2048` | 답변의 최대 길이(토큰) |
| `--context` | 없음 | 변경 이유나 요구사항. 예: `--context "로그인 오류 신고 대응"` |
| `--convention` | `.ai-gitgen.json` | 팀 컨벤션 파일 |
| `--safe-mode` / `--no-safe-mode` | 켜짐 | 마스킹과 전송량 제한 |
| `--max-files`, `--max-lines` | `10`, `200` | 안전 모드의 전송 한도 |

옵션은 명령 뒤에 씁니다. `-model`처럼 하이픈 하나로 적어도 됩니다. 종료 코드는 성공과 변경 없음이 0, 실행 오류가 1, 잘못된 옵션이 2입니다.

프로그램은 초안을 출력하기만 합니다. `git commit`, `git push`, PR 생성은 하지 않습니다.

## 3. 출력 예시

이 프로젝트 자체를 첫 커밋 전에 실행해 **실제 Gemini(`gemini-3.1-flash-lite`)가 만든 결과**입니다. Windows의 PowerShell에서 `python main.py --context "커밋과 PR 작성 시간을 줄이기 위한 도구"`를 실행했습니다.

커밋 메시지의 본문입니다. 제목 줄은 화면 캡처에서 잘려 옮기지 않았습니다. 제목까지 있는 전체 출력은 [docs/real-run.md](docs/real-run.md)에 있습니다.

```text
- git status 및 git diff 결과를 활용하여 커밋 메시지와 PR 초안을 생성하는 핵심 모듈(gitgen/) 구현
- Gemini API 호출을 위한 ai_client와 팀 컨벤션 설정을 지원하는 config 모듈 추가
- README.md 및 실행 기록 문서 등을 포함한 프로젝트 초기 구조 및 CLI 인터페이스 구성
```

같은 실행의 PR 초안입니다.

```text
[INFO] AI API 요청 중... (모델 gemini-3.1-flash-lite, temperature 1.0, max_tokens 2048)
[INFO] 사용 토큰: 입력 2723, 출력 190
[DONE] PR 초안 생성 완료

--- PR Title ---
feat: Git 변경 사항 기반 커밋 메시지 및 PR 초안 자동 생성기 구현
--- PR Body ---
## Why
- Git 변경 사항을 분석하여 커밋 메시지와 Pull Request 초안을 작성하는 반복 업무를 자동화하고 시간을 단축하기 위해 개발함.

## What
- Gemini API를 활용하여 git diff와 status 결과를 요약하는 CLI 도구 구현
- 팀별 컨벤션 설정(.ai-gitgen.json) 및 민감 정보 마스킹 기능 포함
- Python 표준 라이브러리만을 사용하여 추가 의존성 없이 실행 가능하도록 구성

## How to Test
- Google AI Studio에서 발급받은 API 키를 환경변수 AI_API_KEY에 설정
- python main.py commit 또는 python main.py pr 명령 실행
- 생성된 출력물이 변경 사항을 적절히 요약하는지 확인
---------------

[INFO] AI API 호출 횟수: 2회
[INFO] AI가 만든 초안입니다. 내용을 확인하고 고친 뒤 사용해 주세요.
```

형식 규칙은 모두 지켰지만 그대로 쓰기에는 다듬을 곳이 있습니다. 예를 들어 Why 문장에만 마침표가 있고, How to Test에는 기대 결과(커밋 제목 72자 이내, PR 섹션 3개)가 없습니다. 이런 부분은 사용자가 고쳐야 합니다.

가짜 AI 서버로 기능별 흐름을 확인한 기록은 [docs/execution-log.md](docs/execution-log.md)에 있습니다.

오류가 나면 원인을 알려 줍니다. 아래는 틀린 키로 **실제 Gemini 서버**에 요청한 결과입니다.

```text
[ERROR] AI API 호출 실패(HTTP 400): 인증 실패입니다. AI_API_KEY 값과 키의 권한을 확인해 주세요.
  서버 메시지: Please pass a valid API key
```

## 4. 민감정보와 안전 모드

안전 모드는 기본으로 켜져 있고, 다음 순서로 적용됩니다.

1. **파일 제외:** `*.lock`, `package-lock.json`, `*.min.js`, `*.min.css`와 컨벤션 파일의 `exclude`에 적은 파일
2. **마스킹:** API Key, 비밀키, JWT, Bearer 토큰, 주소 속 비밀번호, `password = ...` 같은 값, 이메일, 주민등록번호, 전화번호를 `[MASKED]`로 바꿈. `--context`, 파일 이름, 브랜치 이름에도 적용
3. **전송량 제한:** 최대 10개 파일, 200줄, 한 줄 500자. 작은 파일이 남긴 줄 수는 큰 파일에 배분

`.env`, `*.pem`, `*.key`, `id_rsa*`, `credentials*` 같은 파일의 내용은 안전 모드를 꺼도 보내지 않습니다. 파일 이름은 변경 목록에 포함됩니다.

같은 `config.py`를 `--dry-run`으로 비교한 결과입니다. 값은 모두 예시입니다.

| 안전 모드 ON | 안전 모드 OFF |
| --- | --- |
| `+API_KEY = "[MASKED]"` | `+API_KEY = "sk-example-not-a-real-key-0000"` |
| `+db_password = [MASKED]` | `+db_password = "example-password"` |
| `+CONTACT = "[MASKED] / [MASKED]"` | `+CONTACT = "hong@example.com / 010-0000-0000"` |

정규표현식은 정해진 모양만 찾으므로 모든 민감정보를 잡지는 못합니다. 처음 쓰는 저장소에서는 `--dry-run`으로 보낼 내용을 먼저 확인하세요. Gemini 무료 등급에 보낸 내용은 [Google의 제품 개선에 사용될 수 있으므로](https://ai.google.dev/gemini-api/docs/pricing), 회사 코드나 개인정보가 있는 저장소에는 쓰지 않는 것이 좋습니다.

## 5. 비용과 요청 횟수

- `commit`과 `pr`은 각각 1회, 명령을 생략하면 2회만 호출하고 횟수를 출력합니다. 실패해도 자동으로 다시 호출하지 않습니다.
- 규칙에 어긋난 답변은 다시 요청하지 않고 프로그램이 후처리하므로 추가 비용이 없습니다.
- 권장 사용법: `--dry-run`으로 확인하고, 작은 단위로 커밋하고, 한도 초과(HTTP 429)가 나오면 잠시 기다립니다.

## 6. 팀 컨벤션 적용

저장소 최상위에 `.ai-gitgen.json`을 두면 자동으로 읽습니다. 다른 위치의 파일은 `--convention`으로 지정합니다. [examples/budget-app.json](examples/budget-app.json)은 이전 미션인 budget-app의 커밋 제목 4개를 보고 만든 예시입니다.

| 항목 | 분석한 스타일 | 설정 |
| --- | --- | --- |
| 접두어 | `feat:` 같은 접두어가 없음 | `"types": []` |
| 말투 | "추가", "지원", "구현"처럼 명사로 끝남 | `"rules"` |
| PR 본문 | 확인 항목을 추가하기로 정함 | `"extra_sections": ["Checklist"]` |
| 안전 모드 | 거래 ID를 가리고 CSV 제외 | `"mask_patterns"`, `"exclude"` |

실제 Gemini의 적용 전후 결과는 [docs/real-run.md](docs/real-run.md)에 있습니다. 아래는 후처리만 따로 확인한 결과로, 두 번 모두 가짜 서버가 같은 답변을 보냈고, 프로그램이 컨벤션에 맞게 접두어를 뺐습니다.

```text
적용 전: feat: 나눗셈 함수와 0 나누기 처리 추가
적용 후: 나눗셈 함수와 0 나누기 처리 추가
```

## 7. 과제 목표와 코드 위치

| 과제 목표 | 코드 | 설계 이유 |
| --- | --- | --- |
| REST API 요청, 응답, 예외 처리 | `gitgen/ai_client.py`의 `call` | 표준 라이브러리로 직접 요청해 헤더, 본문, 상태 코드가 코드에 그대로 드러남 |
| 파라미터의 영향 | `gitgen/cli.py`의 옵션, `call`의 요청 본문 | 같은 변경에 값만 바꿔 비교할 수 있음 |
| Git 결과를 입력으로 연결 | `gitgen/git_info.py`의 `collect` | `subprocess`로 실행하고 `-z` 출력으로 한글과 공백이 있는 파일 이름도 정확히 읽음 |
| 양식과 맥락을 담은 프롬프트 | `gitgen/prompts.py`의 `build` | 역할, 작성 규칙, 변경 이유, 변경 내용을 구역으로 나눔 |
| 결과 검증과 다듬기 | `gitgen/formatter.py` | AI는 규칙을 어길 수 있어 길이와 섹션을 코드로 한 번 더 확인 |

**전체 흐름:** `git status`, `git diff` 수집 → 민감정보 처리 → 프롬프트 구성 → AI 호출 → JSON 해석 → 규칙 검사와 후처리 → 출력

- **`temperature`:** 낮으면 비슷한 표현이 반복되고, 높으면 표현이 다양해집니다. Google은 Gemini 3 모델에 기본값 1.0을 [권장](https://ai.google.dev/gemini-api/docs/generate-content/gemini-3)하므로 이 값을 기본으로 했습니다.
- **`max_tokens`:** 답변 길이의 상한입니다. 너무 작으면 문장이 중간에 잘립니다. 이 프로그램은 잘린 답변을 쓰지 않고 값을 늘리라고 안내합니다.

## 8. 선택한 방식과 대안

| 결정 | 고른 방식 | 대안과 고르지 않은 이유 |
| --- | --- | --- |
| 모델 | `gemini-3.1-flash-lite` | 3.5 Flash-Lite와 3.6 Flash는 더 새롭지만 [`temperature`를 무시](https://ai.google.dev/gemini-api/docs/generate-content/whats-new-gemini-3.6)해 파라미터 실험을 할 수 없음 |
| 호출 방법 | `urllib`로 REST 직접 호출 | SDK는 코드가 짧지만 요청과 오류 처리 과정이 가려지고 설치가 필요함 |
| 답변 형식 | JSON으로 받고 프로그램이 양식을 조립 | 완성된 글로 받으면 섹션 제목이 빠지거나 달라질 수 있음 |
| 규칙 위반 | 후처리 | 재생성은 문장이 자연스럽지만 호출 횟수와 비용이 늘어남 |
| 설정 파일 | JSON | YAML은 주석을 쓸 수 있지만 별도 라이브러리가 필요함 |

`gemini-3.1-flash-lite`는 2027년 5월 7일에 [종료될 예정](https://ai.google.dev/gemini-api/docs/deprecations)입니다. 그 뒤에는 `--model`로 바꿔야 합니다. OpenAI 호환 `chat/completions` 형식을 쓰므로 `AI_BASE_URL` 환경변수를 바꾸면 같은 형식을 지원하는 다른 서비스에도 연결할 수 있습니다. Gemini 외의 서비스에서는 확인하지 않았습니다.

## 9. 큰 변경에서의 성능

새 줄을 10개 파일에 나누어 추가하고 측정했습니다. 환경은 Linux, Python 3.13, CPU 4코어이며 한 번씩 측정한 값입니다.

| 추가한 줄 | Git 수집 | 안전 모드 처리 | 전송 글자 수: OFF → ON |
| --- | --- | --- | --- |
| 1,000 | 0.09초 | 0.02초 | 36,789 → 6,379 |
| 10,000 | 0.09초 | 0.13초 | 378,799 → 6,399 |
| 100,000 | 0.16초 | 1.46초 | 3,978,809 → 6,419 |

- **병목:** 정규표현식 마스킹입니다. 자르기 전에 전체를 검사하므로 줄 수에 비례해 늘어납니다. 순서를 바꾸면 빨라지지만 중간에 잘린 비밀키를 놓칠 수 있습니다.
- **완화:** 전송량을 200줄로 제한해 AI 비용과 대기 시간이 변경 크기에 따라 늘지 않습니다.
- **한계:** diff 전체를 메모리에 올리고, 생략된 줄은 AI가 볼 수 없어 요약에서 빠질 수 있습니다.
- **다음 개선:** 파일별로 나눠 처리하고, 큰 변경은 파일별 요약을 합치는 방법이 있습니다. 후자는 호출 횟수가 늘어납니다.

## 10. 테스트와 파일 구조

```bash
python -m unittest
```

테스트는 임시 저장소와 가짜 AI 서버를 쓰므로 인터넷과 API Key가 필요 없습니다. Linux의 Python 3.10과 3.13에서 40개가 통과했습니다. Windows에서도 통과했습니다.

```text
main.py                  실행 파일
gitgen/cli.py            명령, 옵션, 전체 흐름
gitgen/git_info.py       git status, git diff 수집
gitgen/safety.py         마스킹과 전송량 제한
gitgen/config.py         컨벤션 파일 읽기
gitgen/prompts.py        프롬프트
gitgen/ai_client.py      AI API 호출과 오류 처리
gitgen/formatter.py      결과 검증과 후처리
examples/                컨벤션 예시
tests/                   테스트와 가짜 AI 서버
docs/real-run.md         실제 Gemini 실행 결과
docs/execution-log.md    기능별 실행 기록
```
