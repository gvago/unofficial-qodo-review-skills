variable "export_teams" {
  description = "Teams that receive a dedicated report export bucket."
  type        = set(string)
  default     = ["finance", "sales", "ops"]
}

resource "aws_s3_bucket" "export" {
  for_each = var.export_teams
  bucket   = "acme-reporting-export-${each.key}-${var.environment}"
}

resource "aws_s3_bucket_public_access_block" "export" {
  for_each                = aws_s3_bucket.export
  bucket                  = each.value.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "export" {
  for_each = aws_s3_bucket.export
  bucket   = each.value.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
  }
}
