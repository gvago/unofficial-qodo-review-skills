variable "region" {
  description = "AWS region for all resources."
  type        = string
  default     = "eu-west-1"
}

variable "environment" {
  description = "Deployment environment name, used in resource names and tags."
  type        = string
}

variable "ci_users" {
  description = "Names of the IAM users the CI system uses to publish reports."
  type        = list(string)
  default     = ["build", "deploy"]
}

variable "alert_emails" {
  description = "Addresses subscribed to reporting alerts."
  type        = set(string)
  default     = []
}

variable "enable_report_versioning" {
  description = "Keep previous versions of report objects."
  type        = bool
  default     = true
}
