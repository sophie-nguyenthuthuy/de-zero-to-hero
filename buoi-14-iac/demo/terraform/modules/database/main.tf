# Module database: Postgres container + volume bền vững + init SQL
# tạo schema kho marts công-tơ điện.

terraform {
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
  }
}

# Kéo image Postgres về (giữ local sau khi pull).
resource "docker_image" "postgres" {
  name         = var.image
  keep_locally = true
}

# Volume lưu dữ liệu Postgres bền vững giữa các lần restart.
resource "docker_volume" "pgdata" {
  name = "${var.name_prefix}-pgdata"

  dynamic "labels" {
    for_each = var.labels
    content {
      label = labels.key
      value = labels.value
    }
  }
}

resource "docker_container" "postgres" {
  name     = "${var.name_prefix}-postgres"
  image    = docker_image.postgres.image_id
  hostname = "postgres"
  restart  = "unless-stopped"

  env = [
    "POSTGRES_DB=${var.db_name}",
    "POSTGRES_USER=${var.db_user}",
    "POSTGRES_PASSWORD=${var.db_password}",
  ]

  ports {
    internal = 5432
    external = var.host_port
  }

  networks_advanced {
    name = var.network_name
  }

  volumes {
    volume_name    = docker_volume.pgdata.name
    container_path = "/var/lib/postgresql/data"
  }

  # Nạp script init SQL tạo schema marts khi container khởi động lần đầu.
  upload {
    file    = "/docker-entrypoint-initdb.d/01_marts.sql"
    content = file("${path.module}/init/01_marts.sql")
  }

  healthcheck {
    test     = ["CMD-SHELL", "pg_isready -U ${var.db_user} -d ${var.db_name}"]
    interval = "10s"
    timeout  = "5s"
    retries  = 5
  }

  dynamic "labels" {
    for_each = var.labels
    content {
      label = labels.key
      value = labels.value
    }
  }
}
