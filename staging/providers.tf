terraform {
  required_version = "= 1.13.3"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 6.0.0"
    }
  }
}

provider "aws" {
  region              = "us-east-1"
  allowed_account_ids = [var.account_id]
  default_tags {
    tags = {
      Environment = local.environment
      Owner       = "ismailyoussefyo"
      ManagedBy   = "Terraform"
    }
  }
}
