terraform {
  backend "s3" {
    bucket         = "acme-terraform-state"
    key            = "reporting/prod/terraform.tfstate"
    region         = "eu-west-1"
    encrypt        = true
    use_lockfile   = true
  }
}
