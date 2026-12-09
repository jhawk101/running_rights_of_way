#################################################################################
# COMMANDS                                                                      #
#################################################################################

## Install the virtual environment and the pre-commit hooks
.PHONY: install
install:
	@uv sync
	@uv run pre-commit install

## Delete all compiled Python files
.PHONY: clean
clean:
	find . -type f -name "*.py[co]" -delete
	find . -type d -name "__pycache__" -delete

## Run code quality tools
.PHONY: check
check:
	@echo "Checking lock file consistency with 'pyproject.toml'"
	@uv sync --locked
	@echo "Linting code: Running pre-commit"
	@uv run pre-commit run -a
	@echo "Checking for obsolete dependencies: Running deptry"
	@uv run deptry .

## Run project tests
.PHONY: test
test:
	@uv run pytest tests

## Log in to Polar once and save a refresh token
.PHONY: auth
auth:
	@uv run running_rights_of_way auth

## Download new Polar activities into the local cache
.PHONY: sync
sync:
	@uv run running_rights_of_way sync

## Open the rights of way notebook
.PHONY: notebook
notebook:
	@uv run marimo edit notebooks/20261207-running-rights-of-way-jh.py

#################################################################################
# Self Documenting Commands                                                     #
#################################################################################

.DEFAULT_GOAL := help

define PRINT_HELP_PYSCRIPT
import re, sys; \
lines = '\n'.join([line for line in sys.stdin]); \
matches = re.findall(r'\n## (.*)\n[\s\S]+?\n([a-zA-Z_-]+):', lines); \
print('Available rules:\n'); \
print('\n'.join(['{:25}{}'.format(*reversed(match)) for match in matches]))
endef
export PRINT_HELP_PYSCRIPT

help:
	@python -c "${PRINT_HELP_PYSCRIPT}" < $(MAKEFILE_LIST)
