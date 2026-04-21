import pytest
from httpx import AsyncClient, ASGITransport
from sqlmodel import SQLModel
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.database import get_session
from app.models import Run, Job

TEST_DB = "sqlite+aiosqlite:///:memory:"

@pytest.fixture
async def test_session():
    engine = create_async_engine(TEST_DB)
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    AsyncTestSession = async_sessionmaker(engine, expire_on_commit=False)
    async with AsyncTestSession() as session:
        yield session
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.drop_all)

@pytest.fixture
async def client(test_session):
    from app.main import app
    async def override_get_session():
        yield test_session
    app.dependency_overrides[get_session] = override_get_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_create_run(client):
    resp = await client.post("/runs", json={
        "task_description": "Build a login page",
        "routing_mode": "manual",
        "pm_model": "claude-haiku-4-5",
        "brainstorm_enabled": False,
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "pending"
    assert "id" in data

@pytest.mark.asyncio
async def test_get_run_not_found(client):
    resp = await client.get("/runs/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404

@pytest.mark.asyncio
async def test_get_run_returns_run(client, test_session):
    run = Run(task_description="x")
    test_session.add(run)
    await test_session.commit()
    await test_session.refresh(run)
    resp = await client.get(f"/runs/{run.id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == str(run.id)
