variable "region" {
  description = "AWS region for all resources."
  type        = string
  default     = "eu-west-1"
}

variable "environment" {
  description = "Deployment environment name, used in resource names and tags."
  type        = string
  default     = "prod"
}

variable "vpc_name" {
  description = "Name tag of the shared VPC the reporting service runs in."
  type        = string
  default     = "acme-prod"
}

variable "app_db_instance_class" {
  description = "Instance class of the application database."
  type        = string
  default     = "db.t4g.medium"
}
