# Module storage: LocalStack giả lập S3 cho file CSV công-tơ thô.
# Container LocalStack tự tạo bucket qua biến môi trường + init hook.

terraform {
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
  }
}

resource "docker_image" "localstack" {
  name         = var.localstack_image
  keep_locally = true
}

resource "docker_container" "localstack" {
  name     = "${var.name_prefix}-localstack"
  image    = docker_image.localstack.image_id
  hostname = "localstack"
  restart  = "unless-stopped"

  env = [
    "SERVICES=s3",
    "DEBUG=0",
    "DEFAULT_REGION=ap-southeast-1",
    "BUCKET_NAME=${var.bucket_name}",
  ]

  ports {
    internal = 4566
    external = var.host_port
  }

  networks_advanced {
    name = var.network_name
  }

  # Script init tạo bucket S3 khi LocalStack sẵn sàng.
  upload {
    file       = "/etc/localstack/init/ready.d/create_bucket.sh"
    executable = true
    content    = <<-EOT
      #!/bin/sh
      awslocal s3 mb s3://${var.bucket_name} || true
      awslocal s3api put-bucket-versioning \
        --bucket ${var.bucket_name} \
        --versioning-configuration Status=Enabled || true
    EOT
  }

  dynamic "labels" {
    for_each = var.labels
    content {
      label = labels.key
      value = labels.value
    }
  }
}
