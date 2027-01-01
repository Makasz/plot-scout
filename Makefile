.PHONY: test check
test:
	python3 -m pytest -q

check: test
	ruff check .
	ruff format --check .
	mypy
