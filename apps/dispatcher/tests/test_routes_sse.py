import pytest
import asyncio
from httpx import AsyncClient, ASGITransport
from sqlmodel import SQLModel
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.database import get_session
from app.models import Run
from app.sse import sse_manager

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
async def test_sse_stream_receives_event(client, test_session):
    run = Run(task_description="stream test")
    test_session.add(run)
    await test_session.commit()
    await test_session.refresh(run)
    run_id = str(run.id)

    async def _publish():
        await asyncio.sleep(0.05)
        await sse_manager.publish(run_id, "run_started", {"run_id": run_id})
        await asyncio.sleep(0.05)
        await sse_manager.publish(run_id, "run_completed", {"run_id": run_id})

    asyncio.create_task(_publish())

    chunks = []
    async with client.stream("GET", f"/runs/{run_id}/stream") as resp:
        assert resp.status_code == 200
        async for line in resp.aiter_lines():
            chunks.append(line)
            if "run_completed" in line:
                break

    assert any("run_started" in c for c in chunks)

@pytest.mark.asyncio
async def test_human_input_returns_ok(client, test_session):
    run = Run(task_description="human test")
    test_session.add(run)
    await test_session.commit()
    await test_session.refresh(run)
    resp = await client.post(f"/runs/{run.id}/human_input", json={"response": "continue"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
