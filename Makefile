.PHONY: lint test demo

lint:
	uv run ruff check .
	uv run ruff format --check .

test:
	uv run pytest -q

demo:
	uv run python -m qa_agent run --target $(TARGET) --level L1
