from unittest.mock import Mock, patch
from uuid import uuid4
import pytest
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exception import ActivityNotFoundError, SessionNotFoundError, ActiveSessionAlreadyExistsError, SessionAlreadyStoppedError, SessionNotCompletedError
from app.db.models import TimeSession, Activity
from app.schemas.time_session import TimeSessionStart
from app.services.time_session_service import get_sessions, get_session, start_session, stop_session, patch_comment



pytestmark = pytest.mark.anyio

async def test_get_sessions_activity_not_found():
    activity_id = uuid4()
    db = Mock(spec=AsyncSession)

    with  patch(
        "app.services.time_session_service.get_activity",
        return_value=None
    ) as mock:
        with pytest.raises(ActivityNotFoundError):
            await get_sessions(db, activity_id)

        db.scalars.assert_not_called()
        mock.assert_awaited_once_with(db, activity_id)


async def test_get_sessions_returns_list():
    sessions = [
        TimeSession(activity_id=uuid4()),
        TimeSession(activity_id=uuid4()),
    ]

    result = Mock()
    result.all.return_value = sessions

    db = Mock(spec=AsyncSession)
    db.scalars.return_value = result

    actual_sessions = await get_sessions(db)

    assert sessions == actual_sessions
    db.scalars.assert_awaited_once()


async def test_get_session_success():
    session_id = uuid4()
    result = TimeSession(activity_id=uuid4())
    db = Mock(spec=AsyncSession)
    db.get.return_value = result

    session = await get_session(db, session_id)

    assert session is result
    db.get.assert_awaited_once_with(TimeSession, session_id)


async def test_get_session_activity_not_found():
    db = Mock(spec=AsyncSession)
    db.get.return_value = None
    session_id = uuid4()

    with pytest.raises(SessionNotFoundError):
        await get_session(db, session_id)


async def test_start_session_success():
    activity = Activity(id=uuid4())
    db = Mock(spec=AsyncSession)
    data = TimeSessionStart(activity_id=activity.id)

    with patch(
        "app.services.time_session_service.get_activity",
        return_value = activity
    ):
        with patch(
            "app.services.time_session_service.get_sessions",
            return_value = []
        ):
            result = await start_session(db, data)

            assert result.activity_id == data.activity_id
            db.commit.assert_awaited_once()


async def test_start_session_not_found():
    db = Mock(spec=AsyncSession)
    data = TimeSessionStart(activity_id=uuid4())

    with patch(
        "app.services.time_session_service.get_activity",
        return_value = None
    ):
        with pytest.raises(ActivityNotFoundError):
            await start_session(db, data)


async def test_start_session_active_session_already_exists():
    db = Mock(spec=AsyncSession)
    data = TimeSessionStart(activity_id=uuid4())
    activity = Activity(id=uuid4())
    sessions = [
        TimeSession(activity_id=uuid4()),
        TimeSession(activity_id=uuid4()),
    ]

    with patch(
        "app.services.time_session_service.get_activity",
        return_value = activity
    ):
        with patch(
            "app.services.time_session_service.get_sessions",
            return_value = sessions
        ):
            with pytest.raises(ActiveSessionAlreadyExistsError):
                await start_session(db, data)


async def test_stop_session_success():
    started_at = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    ended_at = datetime(2026, 1, 1, 12, 5, 0, tzinfo=timezone.utc)
    session_id = uuid4()
    session = TimeSession(
        id=session_id,
        activity_id=uuid4(),
        started_at=started_at,
        ended_at=None,
    )
    db = Mock(spec=AsyncSession)
    db.get.return_value = session

    with patch("app.services.time_session_service.datetime") as mock_datetime:
        mock_datetime.now.return_value = ended_at

        result = await stop_session(db, session_id)

        assert result is session
        assert result.ended_at == ended_at
        assert result.duration_seconds == 300
        assert result.started_at == started_at
        db.commit.assert_awaited_once()


async def test_stop_session_not_found():
    db = Mock(spec=AsyncSession)
    db.get.return_value = None
    session_id = uuid4()

    with pytest.raises(SessionNotFoundError):
        await stop_session(db, session_id)


async def test_stop_session_already_stopped():
    started_at = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    ended_at = datetime(2026, 1, 1, 12, 5, 0, tzinfo=timezone.utc)
    session_id = uuid4()
    session = TimeSession(
        id=session_id,
        activity_id=uuid4(),
        started_at=started_at,
        ended_at=ended_at,
        duration_seconds=300,
    )
    db = Mock(spec=AsyncSession)
    db.get.return_value = session

    with pytest.raises(SessionAlreadyStoppedError):
        await stop_session(db, session_id)

    assert session.ended_at == ended_at
    assert session.duration_seconds == 300
    db.commit.assert_not_awaited()


async def test_patch_comment_success():
    started_at = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    ended_at = datetime(2026, 1, 1, 12, 5, 0, tzinfo=timezone.utc)
    session_id = uuid4()
    session = TimeSession(
        id=session_id,
        activity_id=uuid4(),
        started_at=started_at,
        ended_at=ended_at,
    )
    db = Mock(spec=AsyncSession)
    db.get.return_value = session
    comment = "Mr Byba"

    result = await patch_comment(db, session_id, comment)

    assert result.comment == comment
    db.commit.assert_awaited_once()


async def test_patch_comment_not_found():
    db = Mock(spec=AsyncSession)
    db.get.return_value = None
    session_id = uuid4()
    comment = "Mr Byba"

    with pytest.raises(SessionNotFoundError):
        await patch_comment(db, session_id, comment)


async def test_patch_comment_session_not_completed():
    started_at = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    session_id = uuid4()
    session = TimeSession(
        id=session_id,
        activity_id=uuid4(),
        started_at=started_at,
        ended_at=None,
    )
    db = Mock(spec=AsyncSession)
    db.get.return_value = session
    comment = "Mr Byba"

    with pytest.raises(SessionNotCompletedError):
        await patch_comment(db, session_id, comment)