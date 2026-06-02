variable "name_prefix" {
  description = "Tiền tố tên tài nguyên (project-environment)"
  type        = string
}

variable "subnet" {
  description = "Dải subnet CIDR cho network"
  type        = string
  default     = "172.28.0.0/16"
}

variable "labels" {
  description = "Nhãn gắn cho network"
  type        = map(string)
  default     = {}
}
