locals {
  service_name = "ecohome-companion-${var.environment}"
  common_labels = {
    app         = "ecohome-companion"
    track       = "agents-for-good"
    environment = var.environment
    managed_by  = "terraform"
  }

  required_apis = [
    "aiplatform.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudtrace.googleapis.com",
    "dlp.googleapis.com",
    "logging.googleapis.com",
    "modelarmor.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
    "sqladmin.googleapis.com",
    "storage.googleapis.com",
  ]
}

resource "google_project_service" "enabled_apis" {
  for_each = toset(local.required_apis)

  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "agent_images" {
  location      = var.region
  repository_id = "ecohome-companion"
  description   = "Container images for EcoHome Companion ADK agent"
  format        = "DOCKER"
  labels        = local.common_labels

  depends_on = [google_project_service.enabled_apis]
}
