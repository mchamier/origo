.PHONY: fmt lint typecheck test validate docs check

fmt:
	uv run ruff format . && uv run ruff check --fix .

lint:
	uv run ruff format --check . && uv run ruff check .

typecheck:
	uv run mypy src

test:
	uv run pytest -q

validate:
	uv run origo validate spec

docs:
	uv run origo compile spec -o build/docs && uv run sphinx-build -W -b html build/docs build/html

check: lint typecheck test validate
