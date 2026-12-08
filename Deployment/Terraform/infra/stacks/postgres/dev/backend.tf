terraform {
  required_version = ">= 1.6.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }

  backend "azurerm" {
    # Values supplied via -backend-config or workflow env/args
    use_oidc = true
  }
}

provider "azurerm" {
  features {}
  use_oidc = true
}