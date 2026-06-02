output "container_name" {
  description = "Tên container Postgres"
  value       = docker_container.postgres.name
}

output "volume_name" {
  description = "Tên volume dữ liệu Postgres"
  value       = docker_volume.pgdata.name
}

output "host_port" {
  description = "Cổng host kết nối Postgres"
  value       = var.host_port
}
