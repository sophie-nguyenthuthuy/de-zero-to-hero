# Cấu hình TFLint cho dự án ĐiệnLực IaC
# Chạy: tflint --init && tflint --recursive

config {
  # Kiểm tra cả các module con
  call_module_type = "all"
  force            = false
}

plugin "terraform" {
  enabled = true
  preset  = "recommended"
}

# Bắt buộc đặt tên tài nguyên theo snake_case
rule "terraform_naming_convention" {
  enabled = true
  format  = "snake_case"
}

# Mọi biến phải có type
rule "terraform_typed_variables" {
  enabled = true
}

# Mọi biến/output nên có description
rule "terraform_documented_variables" {
  enabled = true
}

rule "terraform_documented_outputs" {
  enabled = true
}

# Cảnh báo comment đáng ngờ
rule "terraform_comment_syntax" {
  enabled = true
}

# Khai báo required_version / required_providers
rule "terraform_required_version" {
  enabled = true
}

rule "terraform_required_providers" {
  enabled = true
}

# Không để biến không dùng
rule "terraform_unused_declarations" {
  enabled = true
}
