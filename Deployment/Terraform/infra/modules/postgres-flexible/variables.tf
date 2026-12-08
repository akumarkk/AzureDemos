variable "server_name" {
  type        = string
  description = "Globally unique name for the Azure PostgreSQL Flexible Server."
}

variable "resource_group_name" {
  type        = string
  description = "Name of the Azure resource group where the PostgreSQL Flexible Server will be deployed."
  default     = "rg-demo-akris"
}

variable "location" {
  type        = string
  description = "Azure region for the PostgreSQL Flexible Server."
  default     = "East US 2"
}

variable "postgres_version" {
  type        = string
  description = "PostgreSQL major engine version (e.g., 16, 17)."
  default     = "16"
}

variable "administrator_login" {
  type        = string
  description = "Administrator username for the PostgreSQL Flexible Server."
  default     = "pgadmin"
}

variable "administrator_password" {
  type        = string
  description = "Administrator password for the PostgreSQL Flexible Server."
  sensitive   = true
  default     = null
}

variable "sku_name" {
  type        = string
  description = "Compute SKU name (e.g., B_Standard_B1ms, GP_Standard_D2s_v3)."
  default     = "B_Standard_B1ms"
}

variable "storage_mb" {
  type        = number
  description = "Max storage size in MB (e.g., 32768 = 32 GB)."
  default     = 32768
}

variable "backup_retention_days" {
  type        = number
  description = "Backup retention period in days (7 to 35)."
  default     = 7
}

variable "zone" {
  type        = string
  description = "Availability zone for the primary server (e.g., '1', '2', '3')."
  default     = null
}

variable "tags" {
  type        = map(string)
  description = "Tags to apply to the PostgreSQL Flexible Server."
  default = {
    Environment = "Dev"
    ManagedBy   = "Terraform"
  }
}