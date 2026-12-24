SHELL := /bin/bash
.SHELLFLAGS := -euo pipefail -c
.DEFAULT_GOAL := help

COMPOSE ?= docker compose
COMPOSE_PROJECT ?= jc-ipam-api
TEST_PROJECT ?= jc-ipam-test
BASE_URL ?= http://127.0.0.1:8001
HOST ?= 127.0.0.1
PORT ?= 8001
VERSION ?= 0.1.0
LIMIT ?= 20
OFFSET ?= 0
CURL_TIMEOUT ?= 10
READY_ATTEMPTS ?= 30
READY_INTERVAL ?= 2
LOG_TAIL ?= 100
FOLLOW ?= 0
DOC_PATH ?=
BODY_FILE ?=
RESOURCE_ID ?=
BACKUP_DIR ?= backups
BACKUP_FILE ?=
VENV ?= .venv
PYTHON ?= $(VENV)/bin/python
TEST_DB_HOST ?= 127.0.0.1
TEST_DB_PORT ?= 5434
TEST_DB_NAME ?= jc_ipam_test
TEST_DB_USER ?= jc_ipam_test
TEST_DB_PASSWORD ?= jc_ipam_test

ifneq (x$(TEST_PROJECT)x,xjc-ipam-testx)
$(error TEST_PROJECT must be exactly: jc-ipam-test)
endif
ifneq (x$(TEST_DB_HOST)x,x127.0.0.1x)
$(error TEST_DB_HOST must be exactly: 127.0.0.1)
endif
ifneq (x$(TEST_DB_PORT)x,x5434x)
$(error TEST_DB_PORT must be exactly: 5434)
endif
ifneq (x$(TEST_DB_NAME)x,xjc_ipam_testx)
$(error TEST_DB_NAME must be exactly: jc_ipam_test)
endif
ifneq (x$(TEST_DB_USER)x,xjc_ipam_testx)
$(error TEST_DB_USER must be exactly: jc_ipam_test)
endif
ifneq (x$(TEST_DB_PASSWORD)x,xjc_ipam_testx)
$(error TEST_DB_PASSWORD must be exactly: jc_ipam_test)
endif

reject-single-quote = $(if $(findstring ',$(2)),$(error $(1) must not contain a single quote))
$(foreach v,COMPOSE COMPOSE_PROJECT TEST_PROJECT BASE_URL HOST PORT VERSION LIMIT OFFSET CURL_TIMEOUT READY_ATTEMPTS READY_INTERVAL LOG_TAIL FOLLOW DOC_PATH BODY_FILE RESOURCE_ID BACKUP_DIR BACKUP_FILE PYTHON TEST_DB_HOST TEST_DB_PORT TEST_DB_NAME TEST_DB_USER TEST_DB_PASSWORD,$(call reject-single-quote,$(v),$($(v))))

.PHONY: help setup build up down restart status logs dev migrations migrate backup count health ready docs subnet-list subnet-get subnet-create subnet-update subnet-delete ip-list ip-get ip-create ip-update ip-delete utilization lint format format-check pip-check test-up test-down test-unit test-integration test coverage check clean require-python api-tools pagination uuid body-file wait-ready test-env test-migrate drift

help: ## Show available targets
	@printf '%s\n' 'JC IPAM API'; awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_.-]+:.*## / {printf "  %-18s %s\n", $$1, $$2}' $(MAKEFILE_LIST); printf '%s\n' '  migrations         Apply database migrations' '  subnet-list        List subnets' '  subnet-get         Get a subnet' '  subnet-create      Create a subnet' '  subnet-update      Update a subnet' '  subnet-delete      Delete a subnet' '  ip-list            List IP addresses' '  ip-get             Get an IP address' '  ip-create          Create an IP address' '  ip-update          Update an IP address' '  ip-delete          Delete an IP address'

setup: ## Create .env without overwriting an existing file
	@test -f .env.example || { echo 'Error: .env.example is missing.' >&2; exit 1; }; test ! -e .env || { echo 'Error: .env already exists; refusing to overwrite it.' >&2; exit 1; }; umask 077; cp .env.example .env; chmod 600 .env
build: ## Build the API image
	@command -v docker >/dev/null || { echo 'Error: docker is required.' >&2; exit 127; }; $(COMPOSE) -p '$(COMPOSE_PROJECT)' build api
up: ## Run migrations, then start the API stack
	@command -v docker >/dev/null || { echo 'Error: docker is required.' >&2; exit 127; }; $(COMPOSE) -p '$(COMPOSE_PROJECT)' run --rm api python -m alembic upgrade head; $(COMPOSE) -p '$(COMPOSE_PROJECT)' up -d --no-build --wait --wait-timeout 120
down: ## Stop the main stack and preserve volumes
	@command -v docker >/dev/null || { echo 'Error: docker is required.' >&2; exit 127; }; $(COMPOSE) -p '$(COMPOSE_PROJECT)' down
restart: ## Restart the API and verify readiness
	@$(COMPOSE) -p '$(COMPOSE_PROJECT)' restart api; $(MAKE) --no-print-directory wait-ready
status: ## Show main-stack status
	@$(COMPOSE) -p '$(COMPOSE_PROJECT)' ps -a
logs: ## Show logs; FOLLOW=1 follows them
	@test '$(LOG_TAIL)' -ge 0 2>/dev/null || { echo 'Error: LOG_TAIL must be non-negative.' >&2; exit 2; }; if [ '$(FOLLOW)' = 1 ]; then $(COMPOSE) -p '$(COMPOSE_PROJECT)' logs --tail '$(LOG_TAIL)' -f; else $(COMPOSE) -p '$(COMPOSE_PROJECT)' logs --tail '$(LOG_TAIL)'; fi
dev: ## Run the local development server
	$(MAKE) --no-print-directory require-python; $(PYTHON) -m uvicorn app.main:app --host '$(HOST)' --port '$(PORT)' --reload
migrations migrate: ## Apply migrations through the API image
	@$(COMPOSE) -p '$(COMPOSE_PROJECT)' run --rm api python -m alembic upgrade head

backup: ## Create a non-overwriting private PostgreSQL dump
	@umask 077; ensure_no_symlink() { p=$$1; case "$$p" in /*) cur=/;; *) cur=$$(pwd -P);; esac; oldIFS=$$IFS; IFS=/; for part in $$p; do [ -n "$$part" ] || continue; [ "$$part" = . ] && continue; if [ "$$part" = .. ]; then cur=$$(dirname -- "$$cur"); continue; fi; cur="$$cur/$$part"; [ ! -L "$$cur" ] || { echo "Error: backup path contains a symlink: $$cur" >&2; exit 2; }; done; IFS=$$oldIFS; }; ensure_no_symlink '$(BACKUP_DIR)'; root=$$(realpath -m -- '$(BACKUP_DIR)'); case "$$root" in /*) ;; *) echo 'Error: backup paths must be absolute or resolve inside the workspace.' >&2; exit 2;; esac; file='$(BACKUP_FILE)'; if [ -z "$$file" ]; then file="$$root/jc-ipam-$$(date -u +%Y%m%d-%H%M%S).dump"; else ensure_no_symlink "$$file"; parent=$$(dirname -- "$$file"); parent=$$(realpath -m -- "$$parent"); file="$$parent/$$(basename -- "$$file")"; case "$$file" in "$$root"/*) ;; *) echo 'Error: backup must remain under BACKUP_DIR.' >&2; exit 2;; esac; fi; mkdir -p -- "$${file%/*}"; chmod 700 -- '$(BACKUP_DIR)'; root=$$(realpath -e -- '$(BACKUP_DIR)'); partial="$$file.partial.$$"; trap 'rm -f -- "$$partial"' EXIT HUP INT TERM; $(COMPOSE) -p '$(COMPOSE_PROJECT)' exec -T postgres sh -c 'pg_dump -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -Fc' > "$$partial"; test -s "$$partial"; ln -T -- "$$partial" "$$file" || { echo 'Error: refusing to overwrite backup.' >&2; exit 1; }; rm -- "$$partial"; trap - EXIT HUP INT TERM; chmod 600 -- "$$file"; echo "Created $$file"
count: ## Count subnets and IP addresses
	@$(COMPOSE) -p '$(COMPOSE_PROJECT)' exec -T postgres \
		psql -X -At -v ON_ERROR_STOP=1 \
		-U jc_ipam -d jc_ipam \
		-c "SELECT 'subnets' AS resource, COUNT(*)::bigint AS total FROM subnets UNION ALL SELECT 'ip_addresses' AS resource, COUNT(*)::bigint AS total FROM ip_addresses ORDER BY resource;"

api-tools:
	@command -v curl >/dev/null || { echo 'Error: curl is required.' >&2; exit 127; }; command -v jq >/dev/null || { echo 'Error: jq is required.' >&2; exit 127; }
health: ## Check liveness
	@$(MAKE) --no-print-directory api-tools; curl --fail-with-body --silent --show-error --max-time '$(CURL_TIMEOUT)' '$(BASE_URL)/health' | jq -e '.status == "ok"' >/dev/null
ready: ## Check database readiness
	@$(MAKE) --no-print-directory api-tools; curl --fail-with-body --silent --show-error --max-time '$(CURL_TIMEOUT)' '$(BASE_URL)/ready' | jq -e '.status == "ready" and .database == "connected"' >/dev/null
wait-ready: ## Wait for readiness with bounded retries
	@$(MAKE) --no-print-directory api-tools; test '$(READY_ATTEMPTS)' -ge 1 2>/dev/null && test '$(READY_INTERVAL)' -ge 0 2>/dev/null || { echo 'Error: READY_ATTEMPTS must be positive and READY_INTERVAL non-negative.' >&2; exit 2; }; for attempt in $$(seq 1 '$(READY_ATTEMPTS)'); do if curl --fail-with-body --silent --show-error --max-time '$(CURL_TIMEOUT)' '$(BASE_URL)/ready' | jq -e '.status == "ready" and .database == "connected"' >/dev/null; then echo "Ready on attempt $$attempt."; exit 0; fi; [ "$$attempt" -lt '$(READY_ATTEMPTS)' ] && sleep '$(READY_INTERVAL)'; done; echo 'Error: API did not become ready within the retry limit.' >&2; exit 1
docs: ## Check API documentation endpoints
	@$(MAKE) --no-print-directory api-tools; case '$(DOC_PATH)' in ''|/docs|/redoc|/openapi.json) path=$${DOC_PATH:-/docs};; *) echo 'Error: DOC_PATH must be /docs, /redoc, or /openapi.json.' >&2; exit 2;; esac; curl --fail --silent --show-error --max-time '$(CURL_TIMEOUT)' "$(BASE_URL)$$path" -o /dev/null

pagination:; @test '$(LIMIT)' -ge 1 2>/dev/null && test '$(LIMIT)' -le 100 2>/dev/null && test '$(OFFSET)' -ge 0 2>/dev/null || { echo 'Error: invalid pagination.' >&2; exit 2; }
uuid:; @$(PYTHON) -c 'import sys, uuid; value=sys.argv[1]; parsed=uuid.UUID(value); raise SystemExit(0 if str(parsed) == value.lower() else 1)' '$(RESOURCE_ID)' 2>/dev/null || { echo 'Error: RESOURCE_ID must be a canonical UUID.' >&2; exit 2; }
body-file:; @test -n '$(BODY_FILE)' && test -f '$(BODY_FILE)' || { echo 'Error: BODY_FILE is required for writes.' >&2; exit 2; }; jq -e 'type == "object"' '$(BODY_FILE)' >/dev/null
define CRUD_template
$(1)-list: ## List $(2)
	@$(MAKE) --no-print-directory api-tools pagination; curl --fail-with-body --silent --show-error --max-time '$(CURL_TIMEOUT)' '$(BASE_URL)/api/v1/$(3)?limit=$(LIMIT)&offset=$(OFFSET)' | jq -e '.items and (.total | numbers)' >/dev/null
$(1)-get: ## Get a $(2)
	@$(MAKE) --no-print-directory api-tools uuid; curl --fail-with-body --silent --show-error --max-time '$(CURL_TIMEOUT)' '$(BASE_URL)/api/v1/$(3)/$(RESOURCE_ID)' | jq -e '.id' >/dev/null
$(1)-create: ## Create $(2) from BODY_FILE
	@$(MAKE) --no-print-directory api-tools body-file; curl --fail-with-body --silent --show-error --max-time '$(CURL_TIMEOUT)' -X POST '$(BASE_URL)/api/v1/$(3)' -H 'Content-Type: application/json' --data-binary '@$(BODY_FILE)' | jq -e '.id' >/dev/null
$(1)-update: ## Update $(2) from BODY_FILE
	@$(MAKE) --no-print-directory api-tools uuid body-file; curl --fail-with-body --silent --show-error --max-time '$(CURL_TIMEOUT)' -X PATCH '$(BASE_URL)/api/v1/$(3)/$(RESOURCE_ID)' -H 'Content-Type: application/json' --data-binary '@$(BODY_FILE)' | jq -e '.id' >/dev/null
$(1)-delete: ## Delete $(2)
	@$(MAKE) --no-print-directory api-tools uuid; curl --fail-with-body --silent --show-error --max-time '$(CURL_TIMEOUT)' -X DELETE '$(BASE_URL)/api/v1/$(3)/$(RESOURCE_ID)' -o /dev/null
endef
$(eval $(call CRUD_template,subnet,subnet,subnets))
$(eval $(call CRUD_template,ip,IP address,ip-addresses))
utilization: ## Show subnet utilization
	@$(MAKE) --no-print-directory api-tools uuid; curl --fail-with-body --silent --show-error --max-time '$(CURL_TIMEOUT)' '$(BASE_URL)/api/v1/subnets/$(RESOURCE_ID)/utilization' | jq -e '.' >/dev/null

require-python:; @test -x '$(PYTHON)' || { echo 'Error: $(PYTHON) is missing.' >&2; exit 1; }
lint: ## Run Ruff lint
	@$(MAKE) --no-print-directory require-python; $(PYTHON) -m ruff check .
format: ## Format Python sources
	@$(MAKE) --no-print-directory require-python; $(PYTHON) -m ruff format .
format-check: ## Check formatting
	@$(MAKE) --no-print-directory require-python; $(PYTHON) -m ruff format --check .
pip-check: ## Verify dependency consistency
	@$(MAKE) --no-print-directory require-python; $(PYTHON) -m pip check
test-up: ## Start only the isolated test database
	@$(COMPOSE) -p '$(TEST_PROJECT)' -f compose.test.yaml up -d --wait
test-down: ## Stop only the isolated test database
	@$(COMPOSE) -p '$(TEST_PROJECT)' -f compose.test.yaml down
test-env:
	@echo 'Test database: $(TEST_DB_HOST):$(TEST_DB_PORT)/$(TEST_DB_NAME)'
test-migrate:
	@$(MAKE) --no-print-directory test-db-validate; POSTGRES_HOST='$(TEST_DB_HOST)' POSTGRES_PORT='$(TEST_DB_PORT)' POSTGRES_DB='$(TEST_DB_NAME)' POSTGRES_USER='$(TEST_DB_USER)' POSTGRES_PASSWORD='$(TEST_DB_PASSWORD)' $(PYTHON) -m alembic upgrade head
test-db-validate:
	@actual=$$($(PYTHON) -c 'from sqlalchemy import create_engine, text; e=create_engine("postgresql+psycopg://jc_ipam_test:jc_ipam_test@127.0.0.1:5434/jc_ipam_test", connect_args={"connect_timeout": 5}); c=e.connect(); print("|".join(c.execute(text("SELECT current_database(), current_user")).one())); c.close(); e.dispose()'); \
		test "$$actual" = 'jc_ipam_test|jc_ipam_test' || \
		{ echo 'Error: test database identity mismatch.' >&2; exit 2; }
drift:
	@POSTGRES_HOST='$(TEST_DB_HOST)' POSTGRES_PORT='$(TEST_DB_PORT)' POSTGRES_DB='$(TEST_DB_NAME)' POSTGRES_USER='$(TEST_DB_USER)' POSTGRES_PASSWORD='$(TEST_DB_PASSWORD)' $(PYTHON) -m alembic check
test-unit: ## Run unit tests with warnings as errors
	@$(MAKE) --no-print-directory require-python; $(PYTHON) -m pytest tests/unit -W error
test-integration: ## Run integration tests with the isolated database
	@$(MAKE) --no-print-directory require-python; $(MAKE) --no-print-directory test-up; $(MAKE) --no-print-directory test-migrate; POSTGRES_HOST='$(TEST_DB_HOST)' POSTGRES_PORT='$(TEST_DB_PORT)' POSTGRES_DB='$(TEST_DB_NAME)' POSTGRES_USER='$(TEST_DB_USER)' POSTGRES_PASSWORD='$(TEST_DB_PASSWORD)' $(PYTHON) -m pytest tests/integration -W error
test: ## Run at least 120 tests with no skips
	@$(MAKE) --no-print-directory require-python; $(MAKE) --no-print-directory test-up; $(MAKE) --no-print-directory test-migrate; set -o pipefail; log=$$(mktemp); trap 'rm -f -- "$$log"' EXIT; $(PYTHON) -m pytest -W error | tee "$$log"; passed=$$(grep -Eo '[0-9]+ passed' "$$log" | tail -1 | awk '{print $$1}' || true); skipped=$$(grep -Eo '[0-9]+ skipped' "$$log" | tail -1 | awk '{print $$1}' || true); test "$${passed:-0}" -ge 120 || { echo 'Error: at least 120 tests are required.' >&2; exit 1; }; test "$${skipped:-0}" -eq 0 || { echo 'Error: skips are forbidden.' >&2; exit 1; }
coverage: ## Require 100% statement and branch coverage
	@$(MAKE) --no-print-directory require-python; $(MAKE) --no-print-directory test-up; $(MAKE) --no-print-directory test-migrate; $(PYTHON) -m pytest -W error --cov=app --cov-branch --cov-report=term-missing --cov-report=json:coverage.json --cov-fail-under=100; $(PYTHON) -c 'import json; t=json.load(open("coverage.json"))["totals"]; assert t["covered_lines"] == t["num_statements"]; assert t["covered_branches"] == t["num_branches"]'
check: ## Run the complete test suite with 100% statement/branch coverage
	@set -e; existing=$$($(COMPOSE) -p '$(TEST_PROJECT)' -f compose.test.yaml ps -q postgres-test 2>/dev/null || true); log=; cleanup() { if [ -z "$$existing" ]; then $(MAKE) --no-print-directory test-down >/dev/null 2>&1 || true; fi; }; on_exit() { rc=$$?; if [ "$$rc" -ne 0 ]; then $(COMPOSE) -p '$(TEST_PROJECT)' -f compose.test.yaml logs --no-color postgres-test >&2 || true; fi; [ -z "$$log" ] || rm -f -- "$$log"; cleanup; exit "$$rc"; }; trap on_exit EXIT; $(MAKE) --no-print-directory require-python; $(MAKE) --no-print-directory test-up; $(MAKE) --no-print-directory test-migrate; $(MAKE) --no-print-directory drift; $(MAKE) --no-print-directory lint; $(MAKE) --no-print-directory format-check; $(MAKE) --no-print-directory pip-check; set -o pipefail; log=$$(mktemp); $(PYTHON) -m pytest -W error --cov=app --cov-branch --cov-report=term-missing --cov-report=json:coverage.json --cov-fail-under=100 | tee "$$log"; passed=$$(grep -Eo '[0-9]+ passed' "$$log" | tail -1 | awk '{print $$1}' || true); skipped=$$(grep -Eo '[0-9]+ skipped' "$$log" | tail -1 | awk '{print $$1}' || true); test "$${passed:-0}" -ge 120 || { echo 'Error: at least 120 tests are required.' >&2; exit 1; }; test "$${skipped:-0}" -eq 0 || { echo 'Error: skips are forbidden.' >&2; exit 1; }; $(PYTHON) -c 'import json; t=json.load(open("coverage.json"))["totals"]; assert t["covered_lines"] == t["num_statements"] and t["covered_branches"] == t["num_branches"]'
clean: ## Remove generated quality artifacts only
	@rm -rf -- .pytest_cache .ruff_cache htmlcov build dist; rm -f -- .coverage .coverage.* coverage.xml coverage.json; find . -maxdepth 1 -type d -name '*.egg-info' -exec rm -rf -- {} +; echo 'Preserved .env, .venv, backups, and volumes.'
