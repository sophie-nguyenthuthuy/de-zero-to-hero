# Môi trường DEV — máy cá nhân/laptop, cấu hình nhẹ.
environment  = "dev"
project_name = "dienluc"

network_subnet = "172.28.0.0/16"

postgres_port = 5432
postgres_db   = "dienluc_marts"
postgres_user = "dienluc"
# postgres_password: KHÔNG đặt ở đây. Dùng: export TF_VAR_postgres_password=...

enable_storage  = true
localstack_port = 4566
raw_bucket_name = "dienluc-dev-raw-meters"

ingestion_replicas      = 1
ingestion_batch_size    = 200
ingestion_schedule_cron = "*/30 * * * *"

labels = {
  cost_center = "data-eng-dev"
}
