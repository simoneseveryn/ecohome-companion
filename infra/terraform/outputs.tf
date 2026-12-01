output "cloud_run_service_url" {
  description = "HTTPS endpoint of the deployed EcoHome Companion Cloud Run service."
  value       = google_cloud_run_v2_service.ecohome_agent.uri
}

output "agent_engine_resource_name" {
  description = "Vertex AI Agent Engine resource name for agents-cli deployment and Memory Bank."
  value       = google_vertex_ai_reasoning_engine.ecohome_agent_engine.name
}

output "runtime_service_account_email" {
  description = "Dedicated least-privilege runtime service account email."
  value       = google_service_account.agent_runtime.email
}

output "artifact_registry_repository" {
  description = "Artifact Registry repository path for container builds."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.agent_images.repository_id}"
}

output "session_db_connection_name" {
  description = "Cloud SQL PostgreSQL connection name backing ADK DatabaseSessionService."
  value       = google_sql_database_instance.sessions.connection_name
}

output "artifacts_bucket_name" {
  description = "GCS bucket for evaluation reports and staging artifacts."
  value       = google_storage_bucket.agent_artifacts.name
}
