.PHONY: check test

check: test

test:
	uv run --extra dev pytest -q
