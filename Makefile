.PHONY: check test

check: test

test:
	PYTHONPATH=.:src:../llm_client uv run --no-project --with pytest --with pydantic --with pyyaml --with jsonschema pytest -q
