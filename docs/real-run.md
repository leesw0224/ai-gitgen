# 실제 Gemini 실행 결과

Windows PowerShell에서 실행한 출력입니다.

## 커밋 메시지와 PR 초안 (기본 컨벤션)

```text
[INFO] 현재 브랜치: docs/real-output
[INFO] Git status 수집 완료: 2개 파일 변경 감지
[INFO] Git diff 수집 완료: 123줄

--- 변경 요약 ---
M  README.md
M  docs/execution-log.md
-----------------

[INFO] 안전 모드 ON: 최대 10개 파일, 200줄
[INFO] 마스킹: 0건
[INFO] 전송할 diff: 파일 2개, 123줄 (생략 0줄)
[INFO] AI API 요청 중... (모델 gemini-3.1-flash-lite, temperature 1.0, max_tokens 2048)
[INFO] 사용 토큰: 입력 2184, 출력 50
[DONE] 커밋 메시지 생성 완료

--- Commit Message ---
docs: 실제 Gemini 실행 결과를 README에 반영

- README.md에 실제 Gemini 실행 출력 예시 추가
- 실제 실행 결과를 포함한 docs/real-run.md 참조 안내 및 문서화
----------------------
[INFO] AI API 요청 중... (모델 gemini-3.1-flash-lite, temperature 1.0, max_tokens 2048)
[INFO] 사용 토큰: 입력 2231, 출력 157
[DONE] PR 초안 생성 완료

--- PR Title ---
docs: 실제 Gemini 실행 결과를 README에 반영
--- PR Body ---
## Why
- 기존 README에 포함된 가짜 AI 답변 예시를 실제 Gemini 실행 결과로 교체하여 정보의 신뢰성을 높이고자 함.

## What
- README.md 내 출력 예시를 실제 Gemini 모델 실행 결과로 업데이트함.
- 실제 실행 기록을 담은 docs/real-run.md 문서를 추가하고 README에서 해당 문서로 링크함.

## How to Test
- README.md 파일을 열어 출력 예시 섹션의 내용이 실제 Gemini 답변 형식으로 변경되었는지 확인합니다.
- 새로 생성된 docs/real-run.md 파일에 실제 Gemini 실행 로그가 포함되어 있는지 확인합니다.
---------------

[INFO] AI API 호출 횟수: 2회
[INFO] AI가 만든 초안입니다. 내용을 확인하고 고친 뒤 사용해 주세요.
```

## 같은 변경에 budget-app 컨벤션 적용

```text
[INFO] 현재 브랜치: docs/real-output
[INFO] Git status 수집 완료: 2개 파일 변경 감지
[INFO] Git diff 수집 완료: 123줄
[INFO] 컨벤션 적용: budget-app.json

--- 변경 요약 ---
M  README.md
M  docs/execution-log.md
-----------------

[INFO] 안전 모드 ON: 최대 5개 파일, 120줄
[INFO] 마스킹: 0건
[INFO] 전송할 diff: 파일 2개, 120줄 (생략 3줄)
[INFO] AI API 요청 중... (모델 gemini-3.1-flash-lite, temperature 1.0, max_tokens 2048)
[INFO] 사용 토큰: 입력 2193, 출력 63
[DONE] 커밋 메시지 생성 완료

--- Commit Message ---
README 및 문서 내 실제 Gemini 실행 결과 반영

- README.md 파일의 출력 예시를 가짜 데이터에서 실제 Gemini 모델의 실행 결과로 교체
- docs/execution-log.md 내 실제 Gemini 실행 기록인 real-run.md 참조 추가
----------------------

[INFO] AI API 호출 횟수: 1회
[INFO] AI가 만든 초안입니다. 내용을 확인하고 고친 뒤 사용해 주세요.
```
