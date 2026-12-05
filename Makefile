.DEFAULT_GOAL:= run

PIP = ./venv/bin/pip
PYTHON = ./venv/bin/python3

venv: 
	@python -m venv venv

build:
	./build.sh

install: venv
	@$(PIP) install -q -r requirements.txt


run: install
	@$(PYTHON) pac-man.py config.json

debug: install
	@$(PYTHON) -m pdb pac-man.py config.json

clean:
	@rm -rf __pycache__
	@rm -rf */__pycache__
	@rm -rf .mypy_cache .pytest_cache .coverage htmlcov
	@rm -rf ./venv
	@rm -rf dist build Pacman.spec

lint: venv
	@$(PIP) install -q flake8 mypy
	@$(PYTHON) -m flake8 . --exclude=venv
	@$(PYTHON) -m mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

test: install
	@$(PIP) install -q pytest pytest-cov
	@$(PYTHON) -m pytest --cov=rules --cov-branch --cov-report=term-missing

lint-strict: venv
	@$(PIP) install -q flake8 mypy
	@$(PYTHON) -m flake8 . --exclude=venv
	@$(PYTHON) -m mypy . --strict

.PHONY: venv build install run debug clean lint lint-strict test