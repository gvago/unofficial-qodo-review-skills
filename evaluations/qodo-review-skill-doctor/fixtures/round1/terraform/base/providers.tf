provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Service     = "reporting"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}
