# The only root file that differs between environments.
terraform {
  cloud {
    workspaces {
      name = "ismail-dev"
    }
  }
}

locals {
  environment = "dev"
}
