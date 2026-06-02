# Môi trường PROD — cấu hình đầy đủ, scale cao, có gate deploy.
environment  = "prod"
project_name = "dienluc"

network_subnet = "172.30.0.0/16"

postgres_port = 5434
postgres_db   = "dienluc_marts"
postgres_user = "dienluc"
# postgres_password: BẮT BUỘC truyền qua secret (TF_VAR_postgres_password).

enable_storage  = true
localstack_port = 4568
raw_bucket_name = "dienluc-prod-raw-meters"

ingestion_replicas      = 3
ingestion_batch_size    = 1000
ingestion_schedule_cron = "*/5 * * * *"

labels = {
  cost_center = "data-eng-prod"
  tier        = "critical"
}
