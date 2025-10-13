.PHONY: venv install run ingest-health ingest-excel compute format lint test

VENV?=.venv
PYTHON?=python3
PIP?=$(VENV)/bin/pip
UVICORN?=$(VENV)/bin/uvicorn
APP=app.api.main:app
DATA_DIR?=$(or $(DATA_DIR),./data)

venv:
$(PYTHON) -m venv $(VENV)
$(PIP) install --upgrade pip
$(PIP) install -r requirements.txt

install: venv

run:
DATA_DIR=$(DATA_DIR) $(UVICORN) --reload --app-dir app --host 0.0.0.0 --port 8000 $(APP)

ingest-health:
DATA_DIR=$(DATA_DIR) $(VENV)/bin/python -m app.cli ingest-health $(file)

ingest-excel:
DATA_DIR=$(DATA_DIR) $(VENV)/bin/python -m app.cli ingest-excel $(dir)

compute:
DATA_DIR=$(DATA_DIR) $(VENV)/bin/python -m app.cli compute

format:
$(VENV)/bin/ruff format app

lint:
$(VENV)/bin/ruff check app

TEST?=

test:
$(VENV)/bin/pytest $(TEST)
