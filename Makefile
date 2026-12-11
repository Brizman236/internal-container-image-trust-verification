# Commandes locales du Lab 1.
# `make` sans argument affiche l'aide ; `make <cible>` exécute une commande.

.DEFAULT_GOAL := help

PYTHON_VERSION ?= python3.11
PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,$(PYTHON_VERSION))

.PHONY: help install dev requests documents notifications init seed reset test lint check

help: ## Affiche cette aide
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z_-]+:.*## / {printf "  %-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Crée le venv et installe les dépendances de développement
	$(PYTHON_VERSION) -m venv .venv
	.venv/bin/python -m pip install -r requirements-dev.txt

dev: ## Lance les trois services et agrège leurs journaux
	$(PYTHON) -m scripts.dev

requests: ## Lance service_requests seul (BFF, port 8001)
	$(PYTHON) -m scripts.serve requests

documents: ## Lance service_documents seul (port 8002)
	$(PYTHON) -m scripts.serve documents

notifications: ## Lance service_notifications seul (port 8003)
	$(PYTHON) -m scripts.serve notifications

init: ## Crée les schémas SQLite des trois services
	$(PYTHON) -m scripts.init_db

seed: ## Crée les données de démonstration si la base est vide
	$(PYTHON) -m scripts.seed

reset: ## Supprime la base et les documents, puis recrée la démo
	$(PYTHON) -m scripts.reset_data

test: ## Lance la suite de tests
	$(PYTHON) -m pytest

lint: ## Vérifie le code avec ruff
	$(PYTHON) -m ruff check .

check: lint test ## Enchaîne le lint puis les tests
