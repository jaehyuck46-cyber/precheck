# 룰싱크 — 대회 공개 전 점검 프로토타입

데이콘 HITL 해커톤 출품작. 운영진이 대회를 공개하기 전에 본문·설정·참가자 화면(단계별 평가 비율)이 서로 맞는지 점검한다.

1. AI가 본문에서 평가 구조를 뽑는다 (`precheck_core/extract.py`, Gemini)
2. 규칙이 설정·참가자 화면과 대조해 A~D 경고 카드를 만든다 (`precheck_core/check.py`)
3. 운영진이 카드마다 수정·무시(사유 필수)·공지(자동 초안) 중 하나를 고르고, 높음 카드를 다 처리해야 공개 버튼이 열린다 (`app.py`)

Gemini 키가 없거나 호출이 실패하면 **데모 모드**(미리 저장한 예시 결과)로 돈다. "공개"와 "공지 등록"은 시연용이라 아무 데도 보내지 않는다.

## 화면

| 탭 | 하는 일 |
|---|---|
| 공개 전 점검 | 대회 선택(V1~V5 또는 직접 입력) → 점검 → 카드 상세(① 본문 근거·앞뒤 문장 펼치기 ② 설정값 ③ 참가자 화면 미리보기) → 수정·무시·공지. 판정 시간 기록(중앙값, CSV) |
| 정답표 비교 | 주 기준: 25개 대회 정답 목록(불일치 20건)으로 점검 결과 JSON을 채점(재현율·정밀도, 오탐 원인 표시, CSV). 보조: 가상 대회 5개를 점검해 20칸 단위로 비교 |
| 가상 대회 보기 | 본문·설정·화면 미리보기, 정답(숨김 기본) |

## 파일

| 파일 | 하는 일 |
|---|---|
| `app.py` | 화면. 제목 `룰싱크`는 keepalive가 깨어 있음 판단에 쓰므로, 바꿀 때는 `scripts/keepalive.py`의 `APP_TITLE`도 같이 바꾼다 |
| `precheck_core/` | 추출·대조·화면 미리보기·공지 초안·정답 비교 (Streamlit 없이 테스트 가능) |
| `data/contests/V1~V5.json` | 가상 대회: 본문, 설정값, 데모용 예시 결과(`demo_extraction`, 사람이 정답대로 적은 것) |
| `data/answer_key.csv` | 가상 대회 정답표 20칸 (대회 × A~D, 불일치 여부, 심각도, 근거, 이유) |
| `data/ground_truth_25.json` | 25개 대회 정답 목록. 외부 판정자 블라인드 판정(~12/20)이 끝날 때까지 저장소에 올리지 않는다(.gitignore). 로컬 파일이나 Secrets의 `GROUND_TRUTH_25_JSON`으로 넣고, 없으면 정답표 탭이 가상 대회 5개 정답표로 예시 동작 |
| `precheck_core/ground_truth.py` | 25개 대회 정답 목록 채점 |
| `data/demo_cache/`, `precheck_core/demo_cache.py` | 데모 모드용 실제 대회 저장 결과 틀과 읽는 코드. 본문 전체 없이 추출 결과·근거 문장 몇 줄·출처·조회일만 저장. 3차까지 25개 대회를 채움 |
| `docs/virtual_contests.md` | 정답표를 읽기 좋게 정리한 문서와 판정자용 빈 판정지 |
| `tests/test_check.py` | 대조 규칙이 정답표를 재현하는지 확인 (`python -m pytest -q`) |
| `requirements.txt` | Streamlit Cloud가 설치할 패키지 (앱용만. Playwright는 넣지 않는다) |
| `scripts/keepalive.py` | Playwright로 `APP_URL`을 열어 깨어 있음 / 깨웠음 / 잠들어 있었음(깨우지 않음) / 실패를 기록 |
| `.github/workflows/keepalive.yml` | 1시간마다 + 수동 실행. 예약 실행은 저장소 변수 `KEEPALIVE_ENABLED`가 `true`일 때만 |

## 가정 ([확인 필요])

- 참가자 화면은 설정의 가중치 칸만 그린다(25개 대회 조사에서 관찰한 규칙). 설정에 AI·상호평가 가중치 칸과 단계 간 합산 비율 칸은 없다고 본다.
- 실제 데이커 설정값의 모양은 모른다. `settings`는 `{"stages": [{"id", "name", "weights": {"심사위원": 100}}]}`로 단순화했다.
- `GEMINI_MODEL`을 Secrets에 넣지 않으면 `gemini-3.5-flash-lite`를 쓴다. `gemini-2.5-flash`는 새 사용자에게 막혀 404가 난다(2026-12-11 배포 앱에서 확인). 더 정확한 추출이 필요하면 Secrets에 `GEMINI_MODEL = "gemini-3.8-flash"`를 넣는다.

## 로컬 실행

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

AI 추출까지 보려면 `.streamlit/secrets.toml`에 `GEMINI_API_KEY = "..."`(필요하면 `GEMINI_MODEL = "..."`)를 넣는다. 25개 대회 정답 목록은 `GROUND_TRUTH_25_JSON = """{...}"""`로 넣을 수 있다. 없으면 데모 모드만 켜진다. 이 파일은 `.gitignore`에 있어 커밋되지 않는다.

## 설정 순서

1. GitHub에 저장소를 만들고 push한다.
2. Streamlit Community Cloud에서 이 저장소의 `app.py`로 앱을 만든다.
   - **Main file path는 반드시 `app.py`.** `scripts/keepalive.py`로 잡히면 `ModuleNotFoundError: playwright`가 난다. (2026-12-09 실제로 겪음. 앱을 지우고 다시 만들어 해결했고, 이때 Secrets도 다시 넣어야 했다)
3. 앱 설정의 Secrets에 `GEMINI_API_KEY = "..."`를 등록한다.
4. 배포된 앱 주소에서 제목과 사이드바의 "키 확인됨"이 보이는지 확인한다.
5. GitHub 저장소 Settings → Secrets and variables → Actions:
   - Secrets에 `APP_URL` (배포된 앱 주소)
   - Variables에 `KEEPALIVE_ENABLED` (측정 중엔 `false`, 평소엔 `true`)
6. Actions 탭에서 keepalive를 수동 실행(wake 켬)해서 "깨어 있었음"이 나오는지 본다.

## 잠드는 시간 측정 계획

문서나 추측으로 채우지 말고 실제 결과로 채운다.

| 항목 | 상태 |
|---|---|
| 트래픽 없이 몇 시간 뒤 잠드는가 (문서상 12시간) | 확인 필요 |
| 잠든 화면의 깨우기 버튼 문구 (`Yes, get this app back up!`로 가정) | 확인 필요 |
| `*.streamlit.app` 주소에서 앱이 iframe 안에 뜨는가 | **확인됨 (2026-12-09)**: 바깥 페이지는 플랫폼 화면("Manage app" 등)뿐이고, 앱 본문은 `.../~/+/` iframe 안에 뜬다. 잠든 화면의 구조는 확인 필요 |
| 깨우기 버튼을 누른 뒤 다시 뜨기까지 걸리는 시간 | 확인 필요 |
| GitHub 예약 실행이 실제로 얼마나 늦게 시작되는가 | 확인 필요 |

측정 방법:

1. `KEEPALIVE_ENABLED`를 `false`로 둔다. (keepalive가 앱을 깨워 버리면 측정이 안 된다)
2. 마지막으로 앱을 연 시각을 적는다. 이후 브라우저로 앱을 열지 않는다. (여는 것 자체가 트래픽이다)
3. 몇 시간 간격으로 keepalive를 **wake 끔**으로 수동 실행한다.
   - 주의: wake를 꺼도 페이지를 여는 것 자체가 트래픽으로 세어지는지는 확인 필요. 그래서 간격을 너무 촘촘히 하지 않는다.
4. 처음 "잠들어 있었음(깨우지 않음)"이 나온 실행의 시각 − 마지막 접속 시각 = 잠드는 시간(상한).
5. 결과가 "실패"면 실행 결과의 `keepalive-screenshot` 아티팩트를 열어 실제 잠든 화면의 버튼 문구와 구조(iframe 여부)를 확인하고 위 표를 채운다.
6. 측정이 끝나면 `KEEPALIVE_ENABLED`를 `true`로 바꿔 1시간마다 깨우게 한다.

## 기록

| 날짜 | 마지막 접속 | 확인 시각 | 결과 | 메모 |
|---|---|---|---|---|
| 2026-12-09 | 20:27 KST (브라우저) | 20:28 KST | 깨어 있었음 (8초, wake 켬) | 첫 배포 확인, 키 확인됨. 이 실행이 측정 시작점 |
