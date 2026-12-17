variable "export_teams" {
  description = "Teams that receive a dedicated report export bucket."
  type        = list(string)
  default     = ["finance", "sales", "ops"]
}

resource "aws_s3_bucket" "export" {
  count  = length(var.export_teams)
  bucket = "acme-reporting-export-${var.export_teams[count.index]}-${var.environment}"
}

resource "aws_s3_bucket_public_access_block" "export" {
  count                   = length(var.export_teams)
  bucket                  = aws_s3_bucket.export[count.index].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "export" {
  count  = length(var.export_teams)
  bucket = aws_s3_bucket.export[count.index].id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
  }
}
