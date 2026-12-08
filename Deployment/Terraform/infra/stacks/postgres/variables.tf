variable "server_name" {
  type        = string
  description = "Globally unique name for the Azure PostgreSQL Flexible Server."
}

variable "resource_group_name" {
  type        = string
  description = "Resource group for the server."
}

variable "location" {
  type        = string
  description = "Azure region for the server."
}

variable "postgres_version" {
  type        = string
  description = "PostgreSQL major engine version (e.g., 16, 17)."
}

variable "administrator_login" {
  type        = string
  description = "Administrator username."
}

variable "administrator_password" {
  type        = string
  sensitive   = true
  description = "Administrator password. Supplied via TF_VAR_administrator_password (PG_ADMIN_PASSWORD secret)."
}

variable "sku_name" {
  type        = string
  description = "Compute SKU name (e.g., B_Standard_B1ms)."
}

variable "storage_mb" {
  type        = number
  description = "Max storage size in MB."
}

variable "backup_retention_days" {
  type        = number
  description = "Backup retention period in days (7 to 35)."
}

variable "zone" {
  type        = string
  default     = null
  description = "Availability zone for the primary server."
}

variable "tags" {
  type        = map(string)
  description = "Tags to apply to the server."
}