# Root module ĐiệnLực — kết nối các module hạ tầng.
# Provider docker provision tài nguyên cục bộ => chạy offline.

provider "docker" {
  host = var.docker_host
}

locals {
  # Tiền tố tên + nhãn chuẩn gắn cho mọi tài nguyên.
  name_prefix = "${var.project_name}-${var.environment}"

  common_labels = merge(
    {
      project     = var.project_name
      environment = var.environment
      managed_by  = "terraform"
      domain      = "smart-metering"
    },
    var.labels,
  )
}

# 1) Mạng nội bộ: mọi container giao tiếp qua đây.
module "network" {
  source = "./modules/network"

  name_prefix = local.name_prefix
  subnet      = var.network_subnet
  labels      = local.common_labels
}

# 2) Database: Postgres + volume + init SQL cho kho marts công-tơ.
module "database" {
  source = "./modules/database"

  name_prefix  = local.name_prefix
  network_name = module.network.network_name
  image        = var.postgres_image
  db_name      = var.postgres_db
  db_user      = var.postgres_user
  db_password  = var.postgres_password
  host_port    = var.postgres_port
  labels       = local.common_labels
}

# 3) Storage: LocalStack S3 cho file CSV thô (bật/tắt theo môi trường).
module "storage" {
  source = "./modules/storage"
  count  = var.enable_storage ? 1 : 0

  name_prefix      = local.name_prefix
  network_name     = module.network.network_name
  localstack_image = var.localstack_image
  bucket_name      = var.raw_bucket_name
  host_port        = var.localstack_port
  labels           = local.common_labels
}

# 4) Ingestion: dịch vụ ingest công-tơ, build từ app/, chạy theo lịch.
module "ingestion" {
  source = "./modules/ingestion"

  name_prefix       = local.name_prefix
  network_name      = module.network.network_name
  image             = var.ingestion_image
  build_context     = "${path.module}/../app"
  replicas          = var.ingestion_replicas
  cron_schedule     = var.ingestion_schedule_cron
  batch_size        = var.ingestion_batch_size
  postgres_host     = module.database.container_name
  postgres_db       = var.postgres_db
  postgres_user     = var.postgres_user
  postgres_password = var.postgres_password
  raw_bucket_name   = var.raw_bucket_name
  labels            = local.common_labels
}
