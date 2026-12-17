variable "aws_region" {
  description = "AWS region to deploy to"
  type        = string
  default     = "eu-north-1"
}

variable "function_name" {
  description = "Name of the Lambda function and prefix for related resources"
  type        = string
  default     = "mira-lite"
}

variable "model" {
  description = "Default OpenAI model used when a request does not name one"
  type        = string
  default     = "gpt-6-luna"
}

variable "log_retention_days" {
  description = "How long CloudWatch keeps the logs"
  type        = number
  default     = 14
}