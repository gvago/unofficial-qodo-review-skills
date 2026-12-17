# reporting-infra

AWS infrastructure for the reporting service. One Terraform root module at the
repository root, applied per environment with a partial backend configuration:

    terraform init -backend-config=envs/<env>/backend.hcl
    terraform plan -var environment=<env>

CI applies the reviewed plan. Address changes go in `moved.tf`.
