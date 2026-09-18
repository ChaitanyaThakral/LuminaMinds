PYTHON ?= python3
USERS ?= 3200
SEED ?= 42

.PHONY: install db db-down simulate load reload dbt freshness docs analysis export-marts dashboard pipeline test

install:
	$(PYTHON) -m pip install -r pipeline/requirements.txt -r dashboard/requirements.txt

# First run only: start from the example settings.
.env:
	cp .env.example .env

# --wait returns once the health check passes, so the loader never starts too early.
db: .env
	docker compose up -d --wait

# Stops the database but keeps its data (the named volume).
db-down:
	docker compose down

simulate:
	$(PYTHON) -m pipeline.simulate.generate --users $(USERS) --seed $(SEED)

load: .env
	$(PYTHON) -m pipeline.load.load_raw

# Use after changing the seed or the rules: empties the raw tables first.
reload: .env
	$(PYTHON) -m pipeline.load.load_raw --reset

# Reads .env the same way the loader does: variables already set (as in CI) win.
DBT = $(PYTHON) -m dotenv -f ../.env run --no-override -- dbt

# Builds every model and runs every test, in dependency order.
dbt: .env
	cd dbt && $(DBT) build

# Has the raw data been loaded recently?
freshness: .env
	cd dbt && $(DBT) source freshness

docs: .env
	cd dbt && $(DBT) docs generate

# Runs the A/B test and the four SQL questions. Results go to analysis/*.md.
# "dbt compile" turns the ref() calls into real table names first.
analysis: .env
	cd dbt && $(DBT) compile
	$(PYTHON) -m analysis.ab_test
	$(PYTHON) -m analysis.run_queries

# Saves the marts as Parquet files, so the dashboard needs no database.
export-marts: .env
	$(PYTHON) -m pipeline.export_marts

dashboard:
	$(PYTHON) -m streamlit run dashboard/analytics_app.py

# Recursive make keeps the order fixed, even with "make -j".
pipeline:
	$(MAKE) db
	$(MAKE) simulate
	$(MAKE) load
	$(MAKE) dbt

test:
	$(PYTHON) -m pytest pipeline/tests
