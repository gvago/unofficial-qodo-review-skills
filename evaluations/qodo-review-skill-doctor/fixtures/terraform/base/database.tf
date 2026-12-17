resource "aws_db_subnet_group" "main" {
  name       = "reporting-${var.environment}"
  subnet_ids = data.aws_subnets.private.ids
}

resource "aws_db_instance" "app" {
  identifier                  = "reporting-app-${var.environment}"
  engine                      = "postgres"
  engine_version              = "16.4"
  instance_class              = var.app_db_instance_class
  allocated_storage           = 50
  storage_encrypted           = true
  db_name                     = "reporting"
  username                    = "reporting_admin"
  manage_master_user_password = true
  db_subnet_group_name        = aws_db_subnet_group.main.name
  vpc_security_group_ids      = [aws_security_group.db.id]
  backup_retention_period     = 7
  deletion_protection         = true
  skip_final_snapshot         = false
  final_snapshot_identifier   = "reporting-app-${var.environment}-final"
}
