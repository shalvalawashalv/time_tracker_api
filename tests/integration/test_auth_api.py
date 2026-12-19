from uuid import uuid4, UUID
from asyncio import TaskGroup, timeout

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.security import verify_password
from app.db.database import get_db
from app.db.models import User
from app.main import app



async def test_registration_invalid_password_hides_input(client):
    response = await client.post(
        "/auth/register",
        json={"username": "alice", "password": "secret!"}
    )

    assert response.status_code == 422
    assert "secret!" not in response.text


async def test_registration_success(db_client, db_connection):
    username = f"tester-{uuid4().hex}"
    password = "test-password-123"

    response = await db_client.post("/auth/register", json={"username": f"  {username.upper()}  ","password": password})
    assert response.status_code == 201
    registered_user = response.json()
    assert set(registered_user) == {"id", "username", "created_at"}
    assert registered_user["username"] == username

    stmt = select(User).where(User.username == username)
    stored_user = (await db_connection.execute(stmt)).one()
    assert stored_user.id == UUID(registered_user["id"])
    assert stored_user.password_hash != password
    assert verify_password(password, stored_user.password_hash)


async def test_registration_duplicate(db_client, db_connection):
    username = f"tester-{uuid4().hex}"

    response = await db_client.post(
        "/auth/register",
        json={
            "username": username,
            "password": "first-password-123",
        },
    )
    assert response.status_code == 201

    stmt = select(User).where(User.username == username)
    original_user = (await db_connection.execute(stmt)).one()
    assert original_user.id == UUID(response.json()["id"])

    response = await db_client.post(
        "/auth/register",
        json={
            "username": f"  {username.upper()}  ",
            "password": "second-password-456",
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "User already exists"

    stored_user = (await db_connection.execute(stmt)).all()
    assert stored_user == [original_user]


async def test_concurrent_registration_creates_one_user(client, db_engine, monkeypatch):
    username = f"tester_{uuid4().hex}"
    payload = {"username": username, "password": "test-password-123"}
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)

    try:
        async with timeout(3), TaskGroup() as group:
            first = group.create_task(client.post("/auth/register", json=payload))
            second = group.create_task(client.post("/auth/register", json=payload))

        responses = (first.result(), second.result())
        assert sorted(response.status_code for response in responses) == [201, 409]

        async with db_engine.connect() as connection:
            stmt = select(User.id).where(User.username == username)
            user_ids = (await connection.execute(stmt)).scalars().all()
        assert len(user_ids) == 1
    finally:
        async with db_engine.begin() as connection:
            await connection.execute(delete(User).where(User.username == username))