output "alarm_arn" {
  description = "ARN of the Lambda error alarm."
  value       = aws_cloudwatch_metric_alarm.errors.arn
}
