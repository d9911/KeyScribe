.DEFAULT_GOAL := dev
CARGO ?= cargo
export CARGO
ifeq ($(OS),Windows_NT)
PYTHON ?= python
else
PYTHON ?= python3
endif
.PHONY: help doctor setup dev all build local run start check test lint fmt fmt-check
help doctor setup dev all build local run start:
	"$(PYTHON)" tools/project.py $@
check: fmt-check lint test
test:
	cd app && $(CARGO) test --locked
lint:
	cd app && $(CARGO) clippy --locked --all-targets --all-features -- -D warnings
fmt:
	cd app && $(CARGO) fmt
fmt-check:
	cd app && $(CARGO) fmt --check
