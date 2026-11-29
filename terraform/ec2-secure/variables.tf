variable "aws_region" {
  description = "AWS region where the demo infrastructure will be created"
  type        = string
  default     = "ap-south-1"

  validation {
    condition     = can(regex("^[a-z]{2}(-[a-z]+)+-[0-9]$", var.aws_region))
    error_message = "aws_region must be a valid AWS region name, for example ap-south-1."
  }
}

variable "project_name" {
  description = "Name prefix used for AWS resources and tags"
  type        = string
  default     = "harness-ollama-terraform"

  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.project_name)) && length(var.project_name) <= 32
    error_message = "project_name must contain only lowercase letters, numbers, and hyphens, and be at most 32 characters."
  }
}

variable "ssh_cidr" {
  description = "Public IPv4 CIDR allowed to connect over SSH"
  type        = string
  default     = "13.201.62.139/32"

  validation {
    condition     = can(cidrhost(var.ssh_cidr, 0))
    error_message = "ssh_cidr must be a valid IPv4 CIDR, for example 203.0.113.10/32."
  }
}
