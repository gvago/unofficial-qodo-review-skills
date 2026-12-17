output "app_db_endpoint" {
  description = "Hostname of the application database."
  value       = aws_db_instance.app.address
}

output "app_db_secret_arn" {
  description = "ARN of the Secrets Manager secret holding the application database master credentials."
  value       = aws_db_instance.app.master_user_secret[0].secret_arn
}

output "logs_bucket" {
  description = "Name of the access-log bucket."
  value       = aws_s3_bucket.access_logs.bucket
}

output "reporting_db_endpoint" {
  description = "Hostname of the reporting warehouse, for the export jobs."
  value       = aws_db_instance.reporting.address
}

output "reporting_db_secret_arn" {
  description = "ARN of the Secrets Manager secret holding the reporting warehouse master credentials."
  value       = aws_db_instance.reporting.master_user_secret[0].secret_arn
}
