output "container_names" {
  description = "Danh sách tên container ingest"
  value       = [for c in docker_container.ingestion : c.name]
}

output "image_id" {
  description = "ID image ingest đã build"
  value       = docker_image.ingestion.image_id
}
