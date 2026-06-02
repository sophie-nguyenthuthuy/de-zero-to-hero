# Output root module — tóm tắt hạ tầng đã provision cho từng môi trường.

output "environment" {
  description = "Môi trường đang triển khai"
  value       = var.environment
}

output "network_name" {
  description = "Tên docker network nội bộ"
  value       = module.network.network_name
}

output "postgres_container" {
  description = "Tên container Postgres marts"
  value       = module.database.container_name
}

output "postgres_dsn" {
  description = "DSN kết nối Postgres marts (ẩn vì chứa mật khẩu)"
  value       = "postgresql://${var.postgres_user}:${var.postgres_password}@localhost:${var.postgres_port}/${var.postgres_db}"
  sensitive   = true
}

output "raw_bucket_endpoint" {
  description = "Endpoint LocalStack S3 (null nếu tắt storage)"
  value       = var.enable_storage ? module.storage[0].s3_endpoint : null
}

output "raw_bucket_name" {
  description = "Tên bucket chứa file công-tơ thô"
  value       = var.raw_bucket_name
}

output "ingestion_container_names" {
  description = "Danh sách container ingest đang chạy"
  value       = module.ingestion.container_names
}
