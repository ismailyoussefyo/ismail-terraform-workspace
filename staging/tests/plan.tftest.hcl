mock_provider "aws" {}
variables {
  account_id = "123456789012"
  topic_arn  = "arn:aws:sns:us-east-1:123456789012:ismail-staging-alerts"
}
run "valid_destination" {
  command = plan
}
run "reject_cross_account" {
  command = plan
  variables { topic_arn = "arn:aws:sns:us-east-1:234567890123:ismail-staging-alerts" }
  expect_failures = [var.topic_arn]
}
run "reject_other_stage" {
  command = plan
  variables { topic_arn = "arn:aws:sns:us-east-1:123456789012:ismail-dev-alerts" }
  expect_failures = [var.topic_arn]
}
run "reject_wrong_region" {
  command = plan
  variables { topic_arn = "arn:aws:sns:eu-west-1:123456789012:ismail-staging-alerts" }
  expect_failures = [var.topic_arn]
}
