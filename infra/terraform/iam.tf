# Least-privilege runtime service account for EcoHome Companion
resource "google_service_account" "agent_runtime" {
  account_id   = "ecohome-agent-${var.environment}"
  display_name = "EcoHome Companion Runtime SA (${var.environment})"
  description  = "Dedicated least-privilege identity for EcoHome Companion on Cloud Run and Vertex AI Agent Engine."
}

locals {
  agent_runtime_roles = [
    "roles/aiplatform.user",
    "roles/cloudsql.client",
    "roles/cloudtrace.agent",
    "roles/dlp.user",
    "roles/logging.logWriter",
    "roles/secretmanager.secretAccessor",
    "roles/storage.objectUser",
  ]
}

resource "google_project_iam_member" "agent_runtime_bindings" {
  for_each = toset(local.agent_runtime_roles)

  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.agent_runtime.email}"
}
