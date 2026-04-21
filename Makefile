.PHONY: up down logs migrate test-dispatcher test-rag test-prompts

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f

migrate:
	docker compose exec dispatcher alembic upgrade head

test-dispatcher:
	cd apps/dispatcher && pytest -v

test-rag:
	cd packages/rag && pytest -v

test-prompts:
	cd packages/prompts && pytest -v
