# Module network: tạo docker network nội bộ cho nền tảng ĐiệnLực.

terraform {
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
  }
}

resource "docker_network" "this" {
  name   = "${var.name_prefix}-net"
  driver = "bridge"

  ipam_config {
    subnet = var.subnet
  }

  dynamic "labels" {
    for_each = var.labels
    content {
      label = labels.key
      value = labels.value
    }
  }
}
