module "alerting" {
  source = "./modules/alerting"
  name   = "reporting-alerts-${var.environment}"
  emails = var.alert_emails
}

resource "aws_cloudwatch_metric_alarm" "report_failures" {
  alarm_name          = "reporting-report-failures-${var.environment}"
  namespace           = "Reporting"
  metric_name         = "ReportFailures"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  alarm_actions       = [module.alerting.topic_arn]
}
