# Policy conftest/OPA kiểm tra terraform plan JSON cho nền tảng ĐiệnLực.
# Chạy: conftest test plan.json --policy policies
package main

import future.keywords.in

# --- Luật 1: mọi docker_container phải có nhãn "environment" ---
deny contains msg if {
	some r in input.resource_changes
	r.type == "docker_container"
	labels := object.get(r.change.after, "labels", [])
	not has_env_label(labels)
	msg := sprintf("Container %q thiếu nhãn 'environment'", [r.address])
}

has_env_label(labels) if {
	some l in labels
	l.label == "environment"
}

# --- Luật 2: cấm mật khẩu Postgres mặc định/rỗng lọt vào plan ---
deny contains msg if {
	some r in input.resource_changes
	r.type == "docker_container"
	some e in object.get(r.change.after, "env", [])
	startswith(e, "POSTGRES_PASSWORD=")
	pw := substring(e, count("POSTGRES_PASSWORD="), -1)
	bad_password(pw)
	msg := sprintf("Container %q dùng mật khẩu Postgres không an toàn", [r.address])
}

bad_password(pw) if pw == ""

bad_password(pw) if pw == "changeme_local_only"
