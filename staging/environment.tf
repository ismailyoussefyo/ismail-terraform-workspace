# The only root file that differs between environments.
terraform {
  cloud {
    workspaces {
      name = "ismail-staging"
    }
  }
}

locals {
  environment = "staging"
}
