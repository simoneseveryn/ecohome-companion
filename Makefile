.PHONY: setup install lint test eval run web server tf-validate docker-build deploy-cloud-run deploy-agent-engine

PYTHON ?= .venv/bin/python
PIP ?= .venv/bin/pip
ADK ?= .venv/bin/adk

setup:
	python3 -m venv .venv
	$(PIP) install --upgrade pip
	$(PIP) install -e ".[dev]"

install:
	$(PIP) install -e ".[dev,gcp]"

lint:
	.venv/bin/ruff check ecohome_agent tests eval
	.venv/bin/mypy ecohome_agent

test:
	$(PYTHON) -m pytest tests/ -v

eval:
	$(PYTHON) eval/run_eval.py --offline

eval-live:
	$(ADK) eval ecohome_agent eval/ecohome_golden.evalset.json --config_file_path eval/test_config.json

run:
	$(PYTHON) -m ecohome_agent.cli

web:
	$(ADK) web .

server:
	.venv/bin/uvicorn ecohome_agent.server:fastapi_app --host 0.0.0.0 --port 8080

tf-validate:
	cd infra/terraform && terraform init -backend=false && terraform fmt -check -recursive && terraform validate

docker-build:
	docker build -t ecohome-companion:latest .

deploy-cloud-run:
	$(ADK) deploy cloud_run \
		--project=$${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT} \
		--region=$${GOOGLE_CLOUD_LOCATION:-us-central1} \
		--service_name=ecohome-companion \
		--with_ui \
		ecohome_agent

deploy-agent-engine:
	agents-cli deploy --project $${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT}
