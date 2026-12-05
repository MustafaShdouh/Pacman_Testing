.DEFAULT_GOAL:= run

PIP = ./venv/bin/pip
PYTHON = ./venv/bin/python3

venv: 
	@python -m venv venv

build:
	./build.sh

install: venv
	@$(PIP) install -q pygame-ce pydantic
	@$(PIP) install -q mazegenerator-2.1.0-py3-none-any.whl


run: install
	@$(PYTHON) pac-man.py config.json

debug: install
	@$(PYTHON) -m pdb pac-man.py config.json

clean:
	@rm -rf __pycache__
	@rm -rf */__pycache__
	@rm -rf .mypy_cache
	@rm -rf ./venv
	@rm -rf dist build Pacman.spec

lint: venv
	@$(PIP) install -q flake8 mypy
	@$(PYTHON) -m flake8 . --exclude=venv
	@$(PYTHON) -m mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

lint-strict: venv
	@$(PIP) install -q flake8 mypy
	@$(PYTHON) -m flake8 . --exclude=venv
	@$(PYTHON) -m mypy . --strict

.PHONY: venv build install run debug clean lint lint-strict