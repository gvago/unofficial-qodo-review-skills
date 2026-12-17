resource "aws_db_instance" "reporting" {
  identifier                  = "reporting-warehouse-${var.environment}"
  engine                      = "postgres"
  engine_version              = "16.4"
  instance_class              = "db.r6g.large"
  allocated_storage           = 200
  storage_encrypted           = true
  db_name                     = "warehouse"
  username                    = "warehouse_admin"
  manage_master_user_password = true
  db_subnet_group_name        = aws_db_subnet_group.main.name
  vpc_security_group_ids      = [aws_security_group.db.id]
  backup_retention_period     = 7
  deletion_protection         = true
  skip_final_snapshot         = false
  final_snapshot_identifier   = "reporting-warehouse-${var.environment}-final"
}
