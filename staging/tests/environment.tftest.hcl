mock_provider "aws" {}

variables {
  environment = "staging"
  account_id  = "123456789012"
  topic_arn   = "arn:aws:sns:us-east-1:123456789012:ismail-staging-alerts"
}

run "valid_destination" {
  command = plan
}

run "reject_wrong_account" {
  command = plan
  variables { topic_arn = "arn:aws:sns:us-east-1:234567890123:ismail-staging-alerts" }
  expect_failures = [var.topic_arn]
}

run "reject_wrong_environment" {
  command = plan
  variables { topic_arn = "arn:aws:sns:us-east-1:123456789012:ismail-prod-alerts" }
  expect_failures = [var.topic_arn]
}

run "reject_wrong_region" {
  command = plan
  variables { topic_arn = "arn:aws:sns:eu-west-1:123456789012:ismail-staging-alerts" }
  expect_failures = [var.topic_arn]
}

run "reject_other_workspace_environment" {
  command = plan
  variables {
    environment = "prod"
    topic_arn   = "arn:aws:sns:us-east-1:123456789012:ismail-prod-alerts"
  }
  expect_failures = [var.environment]
}
