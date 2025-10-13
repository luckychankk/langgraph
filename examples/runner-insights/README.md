# Runner Insights Prototype

This example implements a concept validation prototype for a running analytics service.
It ingests Apple Health exports and optional Excel templates, normalizes the data into a
canonical schema backed by DuckDB/Parquet, computes five behavioural metrics, and exposes
an interactive FastAPI + HTMX interface to explore the scores and download CSV reports.

## 실행 준비 (비개발자용 안내)

아래 단계들은 **처음부터 끝까지** 따라 하면 됩니다. 각 단계가 끝날 때마다 다음 단계로 넘어가세요.

1. **필수 프로그램 설치**
   - Python 3.10 이상이 설치되어 있어야 합니다. 설치되어 있지 않다면 [python.org](https://www.python.org/downloads/)에서 운영체제에 맞는 설치 파일을 내려받아 설치하세요.
   - (선택) `git`이 있으면 저장소를 쉽게 내려받을 수 있습니다. 없다면 [git-scm.com](https://git-scm.com/)에서 설치하세요. `git`이 없더라도 GitHub 웹사이트에서 ZIP 파일을 내려받아 압축을 풀면 됩니다.

2. **프로젝트 내려받기**
   - `git`을 사용할 경우: 터미널(또는 명령 프롬프트)을 열고 아래 명령을 입력합니다.
     ```bash
     git clone https://github.com/langchain-ai/langgraph.git
     ```
   - ZIP으로 받을 경우: [LangGraph 저장소](https://github.com/langchain-ai/langgraph)에 접속해 “Code” → “Download ZIP”을 클릭한 뒤, 압축을 원하는 폴더에 풉니다.

3. **프로젝트 폴더로 이동**
   - 터미널에서 프로젝트를 내려받은 위치로 이동한 뒤, 예제 폴더까지 진입합니다.
     ```bash
     cd langgraph/examples/runner-insights
     ```

4. **가상 환경 만들기**
   - 아래 명령을 실행하면 필요한 파이썬 패키지가 자동으로 설치되는 가상 환경이 생성됩니다.
     ```bash
     make venv
     ```
   - Windows에서 `make` 명령이 없다면 [GNU Make for Windows](http://gnuwin32.sourceforge.net/packages/make.htm)를 설치하거나, 아래 두 명령을 차례로 실행해도 됩니다.
     ```bash
     python -m venv .venv
     .venv\Scripts\activate      # Windows
     # 또는
     source .venv/bin/activate     # macOS / Linux
     pip install -r requirements.txt
     ```

5. **환경 변수 설정 파일 준비**
   - 예제용 설정 파일을 복사해 실제로 사용할 `.env` 파일을 만듭니다.
     ```bash
     cp .env.example .env
     ```
   - Windows 명령 프롬프트에서는 `copy .env.example .env`를 사용하세요.

6. **웹 서버 실행**
   - 아래 명령을 실행하면 웹 서버가 시작됩니다.
     ```bash
     make run
     ```
   - 서버가 시작되면 `http://localhost:8000` 주소가 표시됩니다.

7. **웹 페이지에서 사용하기**
   - 웹 브라우저를 열고 `http://localhost:8000`에 접속합니다.
   - 안내에 따라 Apple Health에서 내보낸 `export.zip` 파일(필수)과, 필요하다면 엑셀 템플릿(선택)을 업로드합니다.
   - “Compute” 버튼을 눌러 최근 8주 기준으로 5가지 지표를 계산합니다.
   - 계산이 끝나면 요약 카드와 자세한 표를 확인하고, 필요 시 CSV 파일을 다운로드할 수 있습니다.

8. **서버 종료하기**
   - 작업이 끝나면 터미널에서 `Ctrl + C`를 눌러 서버를 종료합니다.

위 과정을 모두 마치면 러닝 패턴 분석 프로토타입을 직접 실행해볼 수 있습니다.

## Command line helpers

```bash
make ingest-health file=~/Downloads/export.zip
make ingest-excel dir=./fixtures/excel
make compute
```

## Project layout

```
app/
  api/            # FastAPI application and UI routes
  ingest/         # Apple Health + Excel parsers and canonical normalization
  core/           # Schemas, utilities, and metric implementations
  storage/        # DuckDB + Parquet persistence helpers
  tests/          # Minimal regression tests using sample fixtures
```

## Notes

* The implementation focuses on transparency and traceability of each calculation step.
* GPS privacy controls remove raw coordinates after H3 hashing by default.
* Metric modules prefer scientifically grounded formulas with graceful fallbacks when data
  availability is limited.
