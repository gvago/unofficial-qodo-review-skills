resource "aws_iam_user" "ci" {
  count = length(var.ci_users)
  name  = "reporting-ci-${var.ci_users[count.index]}-${var.environment}"
  path  = "/ci/"
}

resource "aws_iam_user_policy_attachment" "ci" {
  count      = length(var.ci_users)
  user       = aws_iam_user.ci[count.index].name
  policy_arn = aws_iam_policy.publish_reports.arn
}

resource "aws_iam_policy" "publish_reports" {
  name = "reporting-publish-${var.environment}"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:PutObject"]
      Resource = "${aws_s3_bucket.reports.arn}/*"
    }]
  })
}
