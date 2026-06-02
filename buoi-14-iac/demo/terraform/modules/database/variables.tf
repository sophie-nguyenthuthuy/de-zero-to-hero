variable "name_prefix" {
  description = "Tiền tố tên tài nguyên"
  type        = string
}

variable "network_name" {
  description = "Tên docker network để gắn container"
  type        = string
}

variable "image" {
  description = "Image Postgres"
  type        = string
  default     = "postgres:16-alpine"
}

variable "db_name" {
  description = "Tên database marts"
  type        = string
}

variable "db_user" {
  description = "User Postgres"
  type        = string
}

variable "db_password" {
  description = "Mật khẩu Postgres"
  type        = string
  sensitive   = true
}

variable "host_port" {
  description = "Cổng host map tới 5432"
  type        = number
  default     = 5432
}

variable "labels" {
  description = "Nhãn gắn cho tài nguyên"
  type        = map(string)
  default     = {}
}
