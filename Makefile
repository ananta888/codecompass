# CodeCompass developer entry points (stdlib-only; no host dependencies).
PYTHON := python3

.PHONY: test boundaries demo clean

test:
	$(PYTHON) scripts/run_tests.py

boundaries:
	$(PYTHON) scripts/check_slice_boundaries.py

demo:
	$(PYTHON) -m codecompass_slice index --repo tests/fixtures/sample_repo --index /tmp/codecompass-demo/index.json --pretty
	$(PYTHON) -m codecompass_slice query --repo tests/fixtures/sample_repo --index /tmp/codecompass-demo/index.json --question "Calculator add multiply" --pretty

clean:
	rm -rf /tmp/codecompass-demo
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
