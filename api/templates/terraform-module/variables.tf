variable "name" {
  type        = string
  description = "Resource name prefix."
}

variable "environment" {
  type        = string
  description = "Deployment environment: dev, staging, prod."
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}
