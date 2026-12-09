.PHONY: all test lint run run-docker image proto test-docker test-recovery demo-e2e test-e2e clean init-db seed seed-big reset-db web web-dev verify verify-agent

PYTHON ?= python3
VERIFY_ARGS ?=

verify:  ## pipeline đầy đủ: quality, core, Docker integration, Express/Python API, report
	$(PYTHON) scripts/verify.py $(VERIFY_ARGS)

verify-agent:  ## agent E2E thật; cần Codex đã đăng nhập và Docker
	$(PYTHON) scripts/verify.py --suite agent $(VERIFY_ARGS)

all: lint test

web:      ## build giao diện quản trị React (web/dist)
	cd web && npm install && npm run build

web-dev:  ## dev server React (proxy API về :8000, server Python phải đang chạy)
	cd web && npm run dev

test:
	PYTHONPATH=src pytest tests/ -q --ignore=tests/test_admin_ui.py

lint:
	PYTHONPATH=src ruff check src tests

run:
	PYTHONPATH=src python -m sandbox_kit_clone.main

run-docker:  ## server dùng provider Docker (cần `make image` trước)
	SANDBOX_KIT_PROVIDER=docker PYTHONPATH=src python -m sandbox_kit_clone.main

proto:     ## sinh lại code gRPC từ agent/proto/sandbox_agent.proto (cần grpcio-tools)
	cd src && python3 -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. --pyi_out=. \
		sandbox_kit_clone/agent/proto/sandbox_agent.proto

image:     ## build image sandbox sandbox-kit/sandbox:w2
	docker build -t sandbox-kit/sandbox:w2 -f sandbox-image/Dockerfile .

test-docker:  ## chỉ chạy test cần Docker thật
	PYTHONPATH=src pytest tests/ -q -m docker

test-recovery:  ## kiểm chứng W4 (test Docker tự skip nếu daemon/image chưa có)
	PYTHONPATH=src python -m pytest tests/test_lifecycle_recovery.py tests/test_maintenance_gateway.py tests/test_docker_provider.py tests/test_sync_push.py -q

demo-e2e:  ## agent Codex → MCP HTTP → Docker → pull về VFS → stop → kiểm chứng
	python3 scripts/demo_e2e.py --driver codex

test-e2e:  ## cùng luồng, client SDK xác định; không cần tài khoản AI
	python3 scripts/demo_e2e.py --driver sdk

init-db:   ## tạo system.sqlite (idempotent)
	python3 scripts/init_db.py

seed:      ## nạp workspace mẫu cho từng thuật toán + tự kiểm
	python3 scripts/init_db.py --seed

seed-big:  ## như seed + file 33MB đi đường file rời
	python3 scripts/init_db.py --seed --big

reset-db:  ## XÓA data/ rồi nạp lại mẫu (dừng server trước)
	python3 scripts/init_db.py --reset --seed

clean:
	rm -rf data .pytest_cache .ruff_cache
