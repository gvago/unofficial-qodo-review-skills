output "reports_bucket" {
  description = "Name of the reports bucket."
  value       = aws_s3_bucket.reports.bucket
}

output "alerts_topic_arn" {
  description = "ARN of the reporting alerts topic."
  value       = module.alerting.topic_arn
}

output "alerts_account_id" {
  description = "AWS account that owns the alerts topic, for cross-account subscribers."
  value       = provider::aws::arn_parse(module.alerting.topic_arn).account_id
}
