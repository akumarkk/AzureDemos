terraform {
  required_version = ">= 1.10" # S3-native state locking (use_lockfile)
  
  backend "s3" {}
                # bucket/key/region passed by -backend-config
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