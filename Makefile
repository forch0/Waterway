PY := .venv/Scripts/python
PIP := .venv/Scripts/pip

.PHONY: setup dev test lint format types audit migrate compose-up compose-down

setup: ## create venv and install dev dependencies
	python -m venv .venv
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements/dev.txt
	cp -n .env.example .env || true

dev: ## run the dev server locally
	$(PY) manage.py runserver

test: ## run the test suite
	$(PY) -m pytest

lint: ## lint and check formatting
	.venv/Scripts/ruff check .
	.venv/Scripts/ruff format --check .

format: ## auto-fix lint and formatting
	.venv/Scripts/ruff check --fix .
	.venv/Scripts/ruff format .

types: ## typecheck
	.venv/Scripts/mypy .

audit: ## dependency vulnerability scan
	.venv/Scripts/pip-audit -r requirements/base.txt

migrate: ## run database migrations
	$(PY) manage.py migrate

compose-up: ## full dev environment via docker
	docker compose up --build

compose-down:
	docker compose down
