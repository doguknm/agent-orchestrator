from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_session

router = APIRouter(prefix="/unknown-models", tags=["unknown-models"])


@router.get("")
async def list_unknown_models(session: AsyncSession = Depends(get_session)):
    result = await session.execute(text("""
        SELECT model_string,
               SUM(request_count) AS total_requests,
               array_agg(DISTINCT client_id) AS clients,
               MIN(first_seen) AS first_seen,
               MAX(last_seen) AS last_seen
        FROM unknown_model_stats
        GROUP BY model_string
        ORDER BY total_requests DESC
    """))
    rows = result.mappings().all()
    return {
        "unknown_models": [
            {
                "model_string": r["model_string"],
                "total_requests": r["total_requests"],
                "clients": list(r["clients"]),
                "first_seen": r["first_seen"].isoformat() if r["first_seen"] else None,
                "last_seen": r["last_seen"].isoformat() if r["last_seen"] else None,
            }
            for r in rows
        ]
    }
