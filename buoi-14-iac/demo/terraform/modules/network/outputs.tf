output "network_name" {
  description = "Tên docker network đã tạo"
  value       = docker_network.this.name
}

output "network_id" {
  description = "ID docker network"
  value       = docker_network.this.id
}
