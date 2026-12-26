variable "function_name" {
  description = "Unqualified Lambda function name."
  type        = string
  nullable    = false
  validation {
    condition     = can(regex("^[A-Za-z0-9_-]{1,64}$", var.function_name))
    error_message = "Use a Lambda name of 1 to 64 letters, digits, underscores or hyphens."
  }
}

variable "topic_arn" {
  description = "Standard SNS topic for alarm and recovery notifications."
  type        = string
  nullable    = false
  validation {
    condition     = can(regex("^arn:aws(-cn|-us-gov)?:sns:[a-z0-9-]+:[0-9]{12}:[A-Za-z0-9_-]{1,256}$", var.topic_arn))
    error_message = "Supply a standard SNS topic ARN."
  }
}

variable "error_threshold" {
  description = "Number of errors in five minutes that triggers the alarm."
  type        = number
  default     = 1
  nullable    = false
  validation {
    condition     = var.error_threshold >= 1 && floor(var.error_threshold) == var.error_threshold
    error_message = "The error threshold must be a positive integer."
  }
}
