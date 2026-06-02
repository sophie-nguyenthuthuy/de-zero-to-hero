variable "name_prefix" {
  description = "Tiền tố tên tài nguyên"
  type        = string
}

variable "network_name" {
  description = "Tên docker network để gắn container"
  type        = string
}

variable "localstack_image" {
  description = "Image LocalStack"
  type        = string
  default     = "localstack/localstack:3.0"
}

variable "bucket_name" {
  description = "Tên bucket S3 chứa file thô"
  type        = string
}

variable "host_port" {
  description = "Cổng host map tới LocalStack edge (4566)"
  type        = number
  default     = 4566
}

variable "labels" {
  description = "Nhãn gắn cho tài nguyên"
  type        = map(string)
  default     = {}
}
