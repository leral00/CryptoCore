PYTHON ?= python3

.PHONY: test unit integration vectors performance coverage lint-docs

test:
	$(PYTHON) tests/run_tests.py

unit:
	$(PYTHON) tests/run_tests.py unit

integration:
	$(PYTHON) tests/run_tests.py integration

vectors:
	$(PYTHON) tests/run_tests.py vectors

performance:
	$(PYTHON) tests/run_tests.py performance -s

coverage:
	$(PYTHON) -m pytest --cov=cryptocore --cov-report=term-missing tests/unit tests/integration tests/vectors

lint-docs:
	$(PYTHON) -m pytest -q tests/unit/test_docs_and_metadata.py
