variable "project_id" {
  description = "Google Cloud Project ID where EcoHome Companion resources are provisioned."
  type        = string
}

variable "region" {
  description = "Primary Google Cloud region for Vertex AI, Cloud Run, and Cloud SQL."
  type        = string
  default     = "us-central1"
}

variable "environment" {
  description = "Deployment environment label (dev, staging, prod)."
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be one of: dev, staging, prod."
  }
}

variable "container_image" {
  description = "Artifact Registry container image URI for the EcoHome Companion Cloud Run service."
  type        = string
  default     = "us-central1-docker.pkg.dev/PROJECT_ID/ecohome-companion/ecohome-agent:latest"
}

variable "fast_model" {
  description = "Fast-tier Gemini model used for coordinator triage, inventory, and inclusive coaching."
  type        = string
  default     = "gemini-2.5-flash"
}

variable "reasoning_model" {
  description = "Reasoning-tier Gemini model used for carbon footprint auditing and swap planning."
  type        = string
  default     = "gemini-2.5-pro"
}

variable "enable_cloud_dlp" {
  description = "Enable Google Cloud Sensitive Data Protection (Cloud DLP) for PII redaction."
  type        = bool
  default     = true
}

variable "enable_model_armor" {
  description = "Enable Google Cloud Model Armor prompt screening in SafetyAndPolicyGuardrailPlugin."
  type        = bool
  default     = false
}

variable "model_armor_template_id" {
  description = "Optional Model Armor template resource name when enable_model_armor is true."
  type        = string
  default     = ""
}
