variable "season_closed" {
  type        = bool
  default     = true
  description = "Winter parking switch: show closed notice, block app access and disable transactional mail. Reopen only after preparing the next season."
}
output "season_closed" { value = var.season_closed }

resource "aws_s3_bucket" "archives" {
  bucket = "tream-${data.aws_caller_identity.current.account_id}-archives"
  lifecycle { prevent_destroy = true }
}
resource "aws_s3_bucket_public_access_block" "archives" {
  bucket                  = aws_s3_bucket.archives.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_server_side_encryption_configuration" "archives" {
  bucket = aws_s3_bucket.archives.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}
resource "aws_s3_bucket_policy" "archives" {
  bucket = aws_s3_bucket.archives.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Sid       = "RequireTLS", Effect = "Deny", Principal = "*", Action = "s3:*",
    Resource  = [aws_s3_bucket.archives.arn, "${aws_s3_bucket.archives.arn}/*"],
    Condition = { Bool = { "aws:SecureTransport" = "false" } }
  }] })
}
resource "aws_s3_bucket_lifecycle_configuration" "archives" {
  bucket = aws_s3_bucket.archives.id
  rule {
    id     = "2026-volunteer-retention"
    status = "Enabled"
    filter { prefix = "seasons/2026/" }
    expiration { date = "2029-03-06T00:00:00Z" }
  }
  rule {
    id     = "abort-incomplete-uploads"
    status = "Enabled"
    filter { prefix = "" }
    abort_incomplete_multipart_upload { days_after_initiation = 1 }
  }
}
output "archive_bucket" { value = aws_s3_bucket.archives.id }
