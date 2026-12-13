terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

provider "aws" {
  region = "us-west-2"
}

resource "aws_s3_bucket" "demo" {
  # Appends the active workspace name (e.g., default, dev, prod)
  bucket_prefix = "tf-ws-demo-${terraform.workspace}-"
  force_destroy = true

  tags = {
    Environment = terraform.workspace
    ManagedBy   = "Terraform"
  }
}

output "bucket_name" {
  value = aws_s3_bucket.demo.id
}