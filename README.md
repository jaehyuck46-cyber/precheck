# 프리체크(가칭) — 배포 확인용 빈 앱

해커톤 프로토타입을 만들기 전에 두 가지만 확인하는 저장소다.

1. Streamlit Community Cloud에 배포가 막히지 않는가 (Secrets 읽기 포함)
2. 무료 앱이 트래픽 없이 얼마 만에 잠드는가

기능은 없다. 앱은 제목, 현재 시각(KST), "키 확인됨" 여부만 보여 준다.

## 파일

| 파일 | 하는 일 |
|---|---|
| `app.py` | 제목·현재 시각·키 확인 여부 표시. `GEMINI_API_KEY` 값은 출력하지 않는다 |
| `requirements.txt` | Streamlit Cloud가 설치할 패키지 (앱용만. Playwright는 넣지 않는다) |
| `scripts/keepalive.py` | Playwright로 `APP_URL`을 열어 깨어 있음 / 깨웠음 / 잠들어 있었음(깨우지 않음) / 실패를 기록 |
| `.github/workflows/keepalive.yml` | 1시간마다 + 수동 실행. 예약 실행은 저장소 변수 `KEEPALIVE_ENABLED`가 `true`일 때만 |

## 로컬 실행

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

키 확인까지 보려면 `.streamlit/secrets.toml`에 `GEMINI_API_KEY = "..."`를 넣는다. 이 파일은 `.gitignore`에 있어 커밋되지 않는다.

## 설정 순서

1. GitHub에 저장소를 만들고 push한다.
2. Streamlit Community Cloud에서 이 저장소의 `app.py`로 앱을 만든다.
   - **Main file path는 반드시 `app.py`.** `scripts/keepalive.py`로 잡히면 `ModuleNotFoundError: playwright`가 난다. (2026-12-09 실제로 겪음. 앱을 지우고 다시 만들어 해결했고, 이때 Secrets도 다시 넣어야 했다)
3. 앱 설정의 Secrets에 `GEMINI_API_KEY = "..."`를 등록한다.
4. 배포된 앱 주소에서 제목과 "키 확인됨"이 보이는지 확인한다.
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
