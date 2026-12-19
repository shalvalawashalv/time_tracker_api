from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from pydantic_settings import BaseSettings, SettingsConfigDict
import pytest
from app.main import app
from app.db.database import get_db



class Settings(BaseSettings):
    test_database_url: str
    db_echo: bool = False

    model_config = SettingsConfigDict(
        env_file=".env.test",
        extra="ignore"
    )

settings = Settings()


@pytest.fixture(scope="session")
async def db_engine(anyio_backend):
    engine = create_async_engine(
        settings.test_database_url,
        echo=settings.db_echo,
        pool_pre_ping=True,
    )

    if engine.url.database != "time_tracker_test":
        raise RuntimeError("используется не тестовая БД")
    
    yield engine

    await engine.dispose()


@pytest.fixture
async def db_connection(db_engine):
    async with db_engine.connect() as connection:
        transaction = await connection.begin()

        yield connection

        await transaction.rollback()


@pytest.fixture
def override_db_dependency(db_connection):
    SessionLocal = async_sessionmaker(
        bind=db_connection,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

    async def override_get_db():
        async with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    try:
        yield
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def db_client(client, override_db_dependency):
    return client