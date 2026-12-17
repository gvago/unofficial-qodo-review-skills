output "reports_bucket" {
  description = "Name of the reports bucket."
  value       = aws_s3_bucket.reports.bucket
}

output "alerts_topic_arn" {
  description = "ARN of the reporting alerts topic."
  value       = aws_sns_topic.alerts.arn
}
