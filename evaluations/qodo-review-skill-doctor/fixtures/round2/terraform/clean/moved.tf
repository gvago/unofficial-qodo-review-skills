moved {
  from = aws_s3_bucket.report_output
  to   = aws_s3_bucket.reports
}

moved {
  from = aws_iam_user.ci[0]
  to   = aws_iam_user.ci["build"]
}

moved {
  from = aws_iam_user.ci[1]
  to   = aws_iam_user.ci["deploy"]
}

moved {
  from = aws_iam_user_policy_attachment.ci[0]
  to   = aws_iam_user_policy_attachment.ci["build"]
}

moved {
  from = aws_iam_user_policy_attachment.ci[1]
  to   = aws_iam_user_policy_attachment.ci["deploy"]
}

moved {
  from = aws_sns_topic.alerts
  to   = module.alerting.aws_sns_topic.this
}

moved {
  from = aws_sns_topic_subscription.alerts_email
  to   = module.alerting.aws_sns_topic_subscription.email
}
