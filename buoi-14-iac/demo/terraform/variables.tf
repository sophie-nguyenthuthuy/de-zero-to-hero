# Biến đầu vào cho root module ĐiệnLực.
# Mỗi môi trường (dev/staging/prod) nạp giá trị từ file envs/*.tfvars.

variable "environment" {
  description = "Tên môi trường: dev | staging | prod"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là một trong: dev, staging, prod."
  }
}

variable "project_name" {
  description = "Tiền tố đặt tên cho mọi tài nguyên (network, container, volume)"
  type        = string
  default     = "dienluc"
}

variable "docker_host" {
  description = "Endpoint Docker daemon (mặc định socket cục bộ)"
  type        = string
  default     = "unix:///var/run/docker.sock"
}

# --- Mạng ---
variable "network_subnet" {
  description = "Dải subnet cho docker network nội bộ"
  type        = string
  default     = "172.28.0.0/16"
}

# --- Database (Postgres marts) ---
variable "postgres_image" {
  description = "Image Postgres cho kho marts công-tơ"
  type        = string
  default     = "postgres:16-alpine"
}

variable "postgres_db" {
  description = "Tên database marts"
  type        = string
  default     = "dienluc_marts"
}

variable "postgres_user" {
  description = "User Postgres"
  type        = string
  default     = "dienluc"
}

variable "postgres_password" {
  description = "Mật khẩu Postgres (KHÔNG commit thật; truyền qua TF_VAR_ hoặc secret CI)"
  type        = string
  default     = "changeme_local_only"
  sensitive   = true
}

variable "postgres_port" {
  description = "Cổng host map tới Postgres"
  type        = number
  default     = 5432
}

# --- Storage (LocalStack S3) ---
variable "enable_storage" {
  description = "Bật module storage (LocalStack S3 cho file thô meter)"
  type        = bool
  default     = true
}

variable "localstack_image" {
  description = "Image LocalStack giả lập S3"
  type        = string
  default     = "localstack/localstack:3.0"
}

variable "raw_bucket_name" {
  description = "Tên bucket S3 chứa file CSV công-tơ thô"
  type        = string
  default     = "dienluc-raw-meters"
}

variable "localstack_port" {
  description = "Cổng host map tới LocalStack edge"
  type        = number
  default     = 4566
}

# --- Ingestion ---
variable "ingestion_image" {
  description = "Image của dịch vụ ingest công-tơ (build từ thư mục app/)"
  type        = string
  default     = "dienluc/meter-ingestion:local"
}

variable "ingestion_schedule_cron" {
  description = "Lịch chạy ingest (mô tả; container dùng biến CRON_SCHEDULE)"
  type        = string
  default     = "*/15 * * * *"
}

variable "ingestion_batch_size" {
  description = "Số bản ghi mỗi mẻ ingest"
  type        = number
  default     = 500
}

variable "ingestion_replicas" {
  description = "Số bản sao container ingest (mô phỏng scale theo môi trường)"
  type        = number
  default     = 1
}

variable "labels" {
  description = "Nhãn gắn cho mọi tài nguyên Docker (truy vết môi trường)"
  type        = map(string)
  default     = {}
}
