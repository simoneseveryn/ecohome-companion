# Persistent PostgreSQL database backing ADK DatabaseSessionService
resource "google_sql_database_instance" "sessions" {
  name                = "ecohome-sessions-${var.environment}"
  database_version    = "POSTGRES_16"
  region              = var.region
  deletion_protection = var.environment == "prod"

  settings {
    tier = "db-f1-micro"

    backup_configuration {
      enabled = true
    }

    user_labels = local.common_labels
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_sql_database" "ecohome_db" {
  name     = "ecohome_sessions"
  instance = google_sql_database_instance.sessions.name
}

# GCS bucket for agent evaluation reports and staging artifacts
resource "google_storage_bucket" "agent_artifacts" {
  name                        = "${var.project_id}-ecohome-artifacts-${var.environment}"
  location                    = var.region
  uniform_bucket_level_access = true
  force_destroy               = var.environment != "prod"
  labels                      = local.common_labels

  lifecycle_rule {
    condition {
      age = 90
    }
    action {
      type = "Delete"
    }
  }

  depends_on = [google_project_service.enabled_apis]
}
