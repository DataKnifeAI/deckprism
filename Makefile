.PHONY: verify
verify:
	ruff check .
	pytest
