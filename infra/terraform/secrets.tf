# Secret Manager containers — secret values are NEVER stored in Terraform code or state.
# Populate secret versions securely via CLI (`gcloud secrets versions add`) or CI/CD vault.

resource "google_secret_manager_secret" "gemini_api_key" {
  secret_id = "ecohome-gemini-api-key-${var.environment}"
  labels    = local.common_labels

  replication {
    auto {}
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_secret_manager_secret" "session_db_url" {
  secret_id = "ecohome-session-db-url-${var.environment}"
  labels    = local.common_labels

  replication {
    auto {}
  }

  depends_on = [google_project_service.enabled_apis]
}
