PY := .venv/Scripts/python
PIP := .venv/Scripts/pip

.PHONY: setup dev test lint format types audit migrate compose-up compose-down

setup: ## create venv and install dev dependencies
	python -m venv .venv
	$(PIP) install --upgrade pip
	$(PIP) install -r backend/requirements/dev.txt
	cp -n backend/.env.example backend/.env || true

dev: ## run the dev server locally
	cd backend && ../$(PY) manage.py runserver

test: ## run the test suite
	cd backend && ../$(PY) -m pytest

lint: ## lint and check formatting
	cd backend && ../.venv/Scripts/ruff check .
	cd backend && ../.venv/Scripts/ruff format --check .

format: ## auto-fix lint and formatting
	cd backend && ../.venv/Scripts/ruff check --fix .
	cd backend && ../.venv/Scripts/ruff format .

types: ## typecheck
	cd backend && ../.venv/Scripts/mypy .

audit: ## dependency vulnerability scan
	.venv/Scripts/pip-audit -r backend/requirements/base.txt

migrate: ## run database migrations
	cd backend && ../$(PY) manage.py migrate

compose-up: ## full dev environment via docker
	docker compose up --build

compose-down:
	docker compose down
