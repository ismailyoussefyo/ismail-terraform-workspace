module "alarm" {
  source        = "git::https://github.com/ismailyoussefyo/ismail-terraform-module.git?ref=4698e12e0d6d95778abeb30324a283349c63e716"
  function_name = "ismail-${var.environment}"
  topic_arn     = var.topic_arn
}
