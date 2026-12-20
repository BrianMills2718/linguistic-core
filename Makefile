.PHONY: check test

check: test

test:
	PYTHONPATH=. uv run --no-sync pytest -q
