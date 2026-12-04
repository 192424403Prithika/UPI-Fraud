.PHONY: seed benchmark test-backend test-frontend up down

seed:
	cd backend && python -m app.seed.generate_training_data --seed-db --force

benchmark:
	cd backend && python -m app.seed.generate_training_data --benchmark

test-backend:
	cd backend && pytest -v

test-frontend:
	cd frontend && npm test

up:
	docker-compose up --build

down:
	docker-compose down
