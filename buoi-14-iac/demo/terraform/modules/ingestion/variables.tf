variable "name_prefix" {
  description = "Tiền tố tên tài nguyên"
  type        = string
}

variable "network_name" {
  description = "Tên docker network để gắn container"
  type        = string
}

variable "image" {
  description = "Tag image ingest sẽ build"
  type        = string
  default     = "dienluc/meter-ingestion:local"
}

variable "build_context" {
  description = "Đường dẫn thư mục app/ chứa Dockerfile"
  type        = string
}

variable "replicas" {
  description = "Số container ingest"
  type        = number
  default     = 1
}

variable "cron_schedule" {
  description = "Lịch chạy ingest (cron) truyền vào container"
  type        = string
  default     = "*/15 * * * *"
}

variable "batch_size" {
  description = "Số bản ghi mỗi mẻ"
  type        = number
  default     = 500
}

variable "postgres_host" {
  description = "Hostname/tên container Postgres"
  type        = string
}

variable "postgres_db" {
  description = "Tên database marts"
  type        = string
}

variable "postgres_user" {
  description = "User Postgres"
  type        = string
}

variable "postgres_password" {
  description = "Mật khẩu Postgres"
  type        = string
  sensitive   = true
}

variable "raw_bucket_name" {
  description = "Tên bucket S3 chứa file thô"
  type        = string
}

variable "labels" {
  description = "Nhãn gắn cho tài nguyên"
  type        = map(string)
  default     = {}
}
