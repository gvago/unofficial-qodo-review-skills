bucket         = "acme-terraform-state"
key            = "reporting/dr/terraform.tfstate"
region         = "eu-west-1"
encrypt        = true
dynamodb_table = "acme-terraform-locks"
