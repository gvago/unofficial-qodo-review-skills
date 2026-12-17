variable "reporting_db_password" {
  description = "Master password of the reporting database."
  type        = string
  sensitive   = true
}

resource "aws_db_instance" "reporting" {
  identifier                = "reporting-warehouse-${var.environment}"
  engine                    = "postgres"
  engine_version            = "16.4"
  instance_class            = "db.r6g.large"
  allocated_storage         = 200
  storage_encrypted         = true
  db_name                   = "warehouse"
  username                  = "warehouse_admin"
  password                  = var.reporting_db_password
  db_subnet_group_name      = aws_db_subnet_group.main.name
  vpc_security_group_ids    = ["sg-0c1d2e3f4a5b6c7d8"]
  backup_retention_period   = 7
  deletion_protection       = true
  skip_final_snapshot       = false
  final_snapshot_identifier = "reporting-warehouse-${var.environment}-final"
}
