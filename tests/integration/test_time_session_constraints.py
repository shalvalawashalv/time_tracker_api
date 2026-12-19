from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from psycopg.errors import CheckViolation
from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError

from app.db.models import Activity, TimeSession


@pytest.mark.parametrize(
    ("ended_after", "duration_seconds", "constraint_name"),
    [
        (30, -1, "ck_sessions_duration_nonnegative"),
        (-1, 1, "ck_sessions_time_order"),
        (30, None, "ck_sessions_completion_consistent"),
        (None, 30, "ck_sessions_completion_consistent"),
    ],
    ids=["negative-duration", "end-before-start", "missing-duration", "missing-end"],
)
async def test_database_rejects_invalid_session(
    db_connection,
    ended_after,
    duration_seconds,
    constraint_name,
    ):
    activity_id = uuid4()
    await db_connection.execute(insert(Activity).values(id=activity_id, name=f"Odrik-{activity_id}"))

    session_id = uuid4()
    started_at = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    ended_at = (
        started_at + timedelta(seconds=ended_after)
        if ended_after is not None
        else None
    )

    with pytest.raises(IntegrityError) as error:
        async with db_connection.begin_nested():
            await db_connection.execute(
                insert(TimeSession).values(
                    id=session_id,
                    activity_id=activity_id,
                    started_at=started_at,
                    ended_at=ended_at,
                    duration_seconds=duration_seconds,
                )
            )

    assert isinstance(error.value.orig, CheckViolation)
    assert error.value.orig.diag.constraint_name == constraint_name
    assert await db_connection.scalar(
        select(TimeSession.id).where(TimeSession.id == session_id)
    ) is None