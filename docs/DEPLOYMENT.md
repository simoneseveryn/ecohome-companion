# Deployment & Infrastructure Guide

EcoHome Companion supports three deployment workflows: **local development (`adk web`)**, **Cloud Run (`adk deploy cloud_run` / Terraform)**, and **Vertex AI Agent Engine (`agents-cli`)**.

---

## 1. Prerequisites

- Python 3.11+
- Google Cloud SDK (`gcloud`) authenticated (`gcloud auth application-default login`)
- Terraform `>= 1.7` (for Infrastructure as Code)
- Optional: `uv` (to run `uvx google-agents-cli`)

---

## 2. Provision Infrastructure with Terraform (IaC)

All cloud resources are declared in [`infra/terraform/`](../infra/terraform/):
- Required GCP APIs (Vertex AI, Cloud Run, Cloud SQL, Secret Manager, Cloud Trace, Cloud Logging, DLP, Artifact Registry, Model Armor)
- Least-privilege Service Account (`ecohome-agent-<env>`) and scoped IAM bindings
- Secret Manager secret containers (no secret values stored in Terraform!)
- Cloud SQL PostgreSQL 16 database for persistent `DatabaseSessionService`
- GCS bucket for artifacts & evaluation snapshots
- Cloud Run v2 service and Vertex AI Agent Engine (`google_vertex_ai_reasoning_engine`) shell

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
# Update project_id, region, and container_image in terraform.tfvars

terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -out=tfplan
terraform apply tfplan
```

### Populate Secrets Securely in Google Cloud Secret Manager

Never commit secrets to Git or Terraform `.tfvars` files. Add secret versions directly:

```bash
# Example: store Cloud SQL asyncpg connection string in Secret Manager
printf '%s' "postgresql+asyncpg://USER:PASSWORD@/ecohome_sessions?host=/cloudsql/PROJECT:REGION:ecohome-sessions-dev" | \
  gcloud secrets versions add ecohome-session-db-url-dev --data-file=-

# Optional (only if using Gemini API Key instead of Vertex AI ADC):
printf '%s' "YOUR_API_KEY" | \
  gcloud secrets versions add ecohome-gemini-api-key-dev --data-file=-
```

---

## 3. Deploy Using Google `agents-cli` (Vertex AI Agent Engine)

Google Cloud's **`agents-cli`** separates infrastructure provisioning (`infra`) from code deployment (`deploy`):

```bash
# 1. Install or bootstrap agents-cli via uv
uvx google-agents-cli setup

# 2. (Optional) Scaffold/apply single-project infrastructure managed by agents-cli
agents-cli infra single-project --apply

# 3. Deploy EcoHome Companion to Vertex AI Agent Engine
agents-cli deploy --project "$GOOGLE_CLOUD_PROJECT"
```

---

## 4. Deploy Using `adk deploy` (Cloud Run)

You can deploy the ADK package directly to Cloud Run with the built-in interactive web UI:

```bash
adk deploy cloud_run \
  --project="$GOOGLE_CLOUD_PROJECT" \
  --region="us-central1" \
  --service_name="ecohome-companion" \
  --with_ui \
  ecohome_agent
```

Or build and run the hardened non-root container locally:

```bash
docker build -t ecohome-companion:latest .
docker run --rm -p 8080:8080 --env-file .env ecohome-companion:latest
```

---

## 5. Automated CI/CD (GitHub Actions)

- **Continuous Integration ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)):** Runs Ruff lint, Mypy type checks, full `pytest` unit suite, offline golden-dataset evaluation (`eval/run_eval.py --offline`), and `terraform validate` on every push and pull request.
- **Continuous Deployment ([`.github/workflows/deploy.yml`](../.github/workflows/deploy.yml)):** Authenticates to GCP via **Workload Identity Federation** (zero static service account JSON keys), runs `terraform apply`, and deploys to either Cloud Run (`adk deploy`) or Vertex AI Agent Engine (`agents-cli deploy`).
