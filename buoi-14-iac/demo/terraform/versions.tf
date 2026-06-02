# Khai báo phiên bản Terraform và provider.
# Dùng provider docker (kreuzwerker/docker) để chạy HOÀN TOÀN OFFLINE:
# Terraform sẽ provision container/volume/network ngay trên Docker cục bộ,
# không cần tài khoản cloud. LocalStack đóng vai S3 giả lập cho file thô.

terraform {
  required_version = ">= 1.3.0"

  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
  }
}
