# Raccourcis (Linux/macOS). Les commandes équivalentes sont détaillées dans le README.
.PHONY: up down logs test-backend test-frontend e2e lint seed backup

up:            ## Démarrer la pile complète avec Docker
	docker compose up --build -d
down:
	docker compose down
logs:
	docker compose logs -f api worker
seed:          ## Comptes et documents de démonstration
	docker compose exec api python -m app.cli seed-demo
test-backend:  ## Tests backend (PostgreSQL requis, voir docs/testing.md)
	cd backend && python -m pytest --cov=app
test-frontend:
	cd frontend && npm test && npm run build
e2e:
	cd frontend && npx playwright test
lint:
	cd backend && ruff check .
backup:
	./scripts/backup.sh ./backups
