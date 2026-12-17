output "api_url" {
  description = "Base URL of the deployed API"
  value       = aws_apigatewayv2_api.http.api_endpoint
}

output "lambda_function_name" {
  description = "Name of the Lambda function"
  value       = aws_lambda_function.api.function_name
}

output "log_group" {
  description = "CloudWatch log group"
  value       = aws_cloudwatch_log_group.lambda.name
}