module "postgres" {
  source = "../modules/postgres-flexible"

  server_name           = var.server_name
  resource_group_name   = var.resource_group_name
  location              = var.location
  administrator_login   = var.administrator_login
  administrator_password = var.administrator_password
  sku_name              = "B_Standard_B1ms"
  storage_mb            = 32768
  backup_retention_days  = 7
  zone                   = "1"
  tags                   = {
    environment = "dev"
  }
}