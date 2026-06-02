# Module ingestion: build image dịch vụ ingest công-tơ từ app/,
# rồi chạy `replicas` container kết nối Postgres marts theo lịch.

terraform {
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
  }
}

# Build image local từ Dockerfile trong app/ (không cần registry).
resource "docker_image" "ingestion" {
  name = var.image

  build {
    context = var.build_context
    tag     = [var.image]
    label = {
      project = "dienluc"
    }
  }

  # Build lại khi mã nguồn app/ thay đổi.
  triggers = {
    dir_sha = sha1(join("", [for f in fileset(var.build_context, "**") : filesha1("${var.build_context}/${f}")]))
  }
}

resource "docker_container" "ingestion" {
  count = var.replicas

  name     = "${var.name_prefix}-ingestion-${count.index}"
  image    = docker_image.ingestion.image_id
  restart  = "unless-stopped"
  must_run = true

  env = [
    "PG_HOST=${var.postgres_host}",
    "PG_PORT=5432",
    "PG_DB=${var.postgres_db}",
    "PG_USER=${var.postgres_user}",
    "PG_PASSWORD=${var.postgres_password}",
    "BUCKET_NAME=${var.raw_bucket_name}",
    "BATCH_SIZE=${var.batch_size}",
    "CRON_SCHEDULE=${var.cron_schedule}",
    "REPLICA_INDEX=${count.index}",
  ]

  networks_advanced {
    name = var.network_name
  }

  dynamic "labels" {
    for_each = var.labels
    content {
      label = labels.key
      value = labels.value
    }
  }
}
