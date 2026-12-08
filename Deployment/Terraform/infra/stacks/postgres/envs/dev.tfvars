server_name           = "pg-akris-dev-001"
resource_group_name   = "rg-demo-akris"
location              = "Central US"
postgres_version      = "16"
administrator_login   = "pgadmin"
sku_name              = "B_Standard_B1ms"
storage_mb            = 32768
backup_retention_days = 7
# zone                  = "1"

tags = {
  Environment = "Dev"
  ManagedBy   = "Terraform"
}