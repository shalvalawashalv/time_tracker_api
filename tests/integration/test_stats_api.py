from datetime import datetime, timezone, timedelta
from uuid import UUID, uuid4
from sqlalchemy import insert

from app.db.models import TimeSession



async def test_get_stats_correctly(db_client, db_connection):
    activity_ids = []
    for name in ["Backend", "Reading", "Algorithms"]:
        response = await db_client.post("/activities/", json={f"name": f"{name}-{uuid4().hex}"})
        assert response.status_code == 201
        activity_ids.append(response.json()["id"])

    backend_id, reading_id, algorithms_id = activity_ids
    base_start = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    session_data = [
        (backend_id, 1200),
        (backend_id, 1800),
        (backend_id, 600),
        (reading_id, 900),
        (reading_id, None),
    ]

    rows = []
    for index, (activity_id, duration_second) in enumerate(session_data):
        started_at = base_start + timedelta(hours=index)
        ended_at = (
            started_at + timedelta(seconds=duration_second)
            if duration_second is not None
            else None
        )
        rows.append({
            "activity_id": UUID(activity_id),
            "started_at": started_at,
            "ended_at": ended_at,
            "duration_seconds": duration_second,
        })

    await db_connection.execute(insert(TimeSession), rows)

    response = await db_client.get("/stats/by-activity")
    assert response.status_code == 200

    stats_by_activity = {row["activity_id"]: row for row in response.json()}

    backend_stats = stats_by_activity[backend_id]
    assert backend_stats["total_seconds"] == 3600
    assert backend_stats["sessions_count"] == 3

    reading_stats = stats_by_activity[reading_id]
    assert reading_stats["total_seconds"] == 900
    assert reading_stats["sessions_count"] == 1

    assert algorithms_id not in stats_by_activity