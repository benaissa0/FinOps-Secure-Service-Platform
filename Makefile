install:
	pip install -r backend/requirements.txt

seed:
	cd backend && python -m scripts.seed || python ../scripts/seed.py

test:
	cd backend && python -m pytest -q tests

run-backend:
	cd backend && python -m uvicorn app.main:app --reload --port 8000

run-frontend:
	cd frontend && npm run dev

e2e:
	cd backend && python ../scripts/demo_scenarios.py --check

lint:
	ruff check backend || true

.PHONY: install seed test run-backend run-frontend e2e lint
