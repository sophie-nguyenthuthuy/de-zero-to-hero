# Môi trường STAGING — gần giống prod để kiểm thử pipeline.
environment  = "staging"
project_name = "dienluc"

network_subnet = "172.29.0.0/16"

postgres_port = 5433
postgres_db   = "dienluc_marts"
postgres_user = "dienluc"
# postgres_password: truyền qua TF_VAR_postgres_password / secret CI.

enable_storage  = true
localstack_port = 4567
raw_bucket_name = "dienluc-staging-raw-meters"

ingestion_replicas      = 2
ingestion_batch_size    = 500
ingestion_schedule_cron = "*/15 * * * *"

labels = {
  cost_center = "data-eng-staging"
}
