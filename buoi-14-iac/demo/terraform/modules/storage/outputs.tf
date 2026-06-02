output "s3_endpoint" {
  description = "Endpoint LocalStack S3 (dùng cho AWS_ENDPOINT_URL)"
  value       = "http://localhost:${var.host_port}"
}

output "container_name" {
  description = "Tên container LocalStack"
  value       = docker_container.localstack.name
}

output "bucket_name" {
  description = "Tên bucket S3"
  value       = var.bucket_name
}
