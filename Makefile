.RECIPEPREFIX = >
.PHONY: setup test spot-check stress-test check-workbook build-suite build-site lint fmt security clean docs

setup:
> uv sync --extra dev --extra suite --extra verify --extra docs || pip install -e ".[all,dev,suite,verify,docs]"
> pre-commit install || true

test:
> pytest -v

spot-check:
> python spot_check.py

stress-test:
> python stress_test.py

check-workbook:
> python check_workbook.py

build-suite:
> python build.py

build-site:
> python web/build_site.py

lint:
> ruff check .
> mypy src

fmt:
> ruff check --fix .

security:
> gitleaks detect --source . --redact -v

docs:
> mkdocs serve

clean:
> rm -rf _site build dist *.egg-info .pytest_cache .ruff_cache
> find . -type d -name __pycache__ -exec rm -rf {} +
