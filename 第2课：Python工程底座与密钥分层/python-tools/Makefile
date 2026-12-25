.PHONY: install install-dev run test lint format typecheck build clean

PYTHON ?= python3
APP_ENV ?= dev

install:
	$(PYTHON) -m pip install -r requirements.txt

install-dev:
	$(PYTHON) -m pip install -r requirements-dev.txt

run:
	APP_ENV=$(APP_ENV) uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

test:
	APP_ENV=test pytest

lint:
	ruff check app tests

format:
	ruff format app tests

typecheck:
	mypy app

build:
	docker build -t python-tools:latest .

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage coverage.xml logs
