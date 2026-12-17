bucket         = "acme-terraform-state"
key            = "reporting/staging/terraform.tfstate"
region         = "eu-west-1"
encrypt        = true
dynamodb_table = "acme-terraform-locks"
