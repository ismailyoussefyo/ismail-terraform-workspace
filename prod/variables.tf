variable "environment" {
  type        = string
  nullable    = false
  description = "Deployment stage configured on the HCP workspace."
  validation {
    condition     = var.environment == local.environment
    error_message = "The workspace environment must match this directory: ${local.environment}."
  }
}

variable "account_id" {
  type        = string
  nullable    = false
  description = "Expectedjlhnsjs AWS account for this workspace."
  validation {
    condition     = can(regex("^[0-9]{12}$", var.account_id))
    error_message = "Supply a 12-digit AWS account ID."
  }
}

variable "topic_arn" {
  type        = string
  nullable    = false
  description = "Approved regional SNS destination."
  validation {
    condition     = var.topic_arn == "arn:aws:sns:us-east-1:${var.account_id}:ismail-${var.environment}-alerts"
    error_message = "Use the ismail-${var.environment}-alerts topic in the target account and us-east-1."
  }
}
