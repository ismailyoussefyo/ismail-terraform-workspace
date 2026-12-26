module "alarm" {
  source        = "../modules/alarm/4698e12e0d6d95778abeb30324a283349c63e716"
  function_name = "ismail-staging"
  topic_arn     = var.topic_arn
}
