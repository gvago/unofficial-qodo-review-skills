resource "aws_sns_topic" "alerts" {
  name = "reporting-alerts-${var.environment}"
}

resource "aws_sns_topic_subscription" "alerts_email" {
  for_each  = var.alert_emails
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = each.value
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
  alarm_actions       = [aws_sns_topic.alerts.arn]
}
