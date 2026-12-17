resource "aws_iam_user" "ci" {
  for_each = toset(var.ci_users)
  name     = "reporting-ci-${each.key}-${var.environment}"
  path     = "/ci/"
}

resource "aws_iam_user_policy_attachment" "ci" {
  for_each   = aws_iam_user.ci
  user       = each.value.name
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
