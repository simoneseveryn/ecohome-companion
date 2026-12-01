# Vertex AI Agent Engine runtime shell provisioned via IaC for `agents-cli deploy`
resource "google_vertex_ai_reasoning_engine" "ecohome_agent_engine" {
  provider     = google-beta
  display_name = local.service_name
  description  = "EcoHome Companion multi-agent sustainability assistant (Google ADK)"
  region       = var.region

  spec {
    service_account = google_service_account.agent_runtime.email
    agent_framework = "google-adk"
  }

  depends_on = [
    google_project_service.enabled_apis,
    google_project_iam_member.agent_runtime_bindings,
  ]
}
