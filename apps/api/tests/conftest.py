import os

os.environ.setdefault("UNI_ENV", "test")
os.environ.setdefault("UNI_DATABASE_URL", "sqlite+aiosqlite:///:memory:")

from collections.abc import AsyncIterator  # noqa: E402

import httpx  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import Base, get_db  # noqa: E402
from app.engine.providers import NullProvider, ProviderError, ProviderResult  # noqa: E402
from app.engine.skills import load_registry  # noqa: E402
from app.mailer import outbox  # noqa: E402
from app.main import create_app  # noqa: E402
from app.ratelimit import limiter  # noqa: E402


@pytest.fixture(scope="session")
def registry():
    return load_registry(get_settings().skills_dir)


class FakeProvider:
    """Scripted provider for pipeline tests: returns queued payloads in order."""

    name = "fake"
    model = "fake-model"
    configured = True

    def __init__(self, payloads: list[dict | ProviderError]):
        self.payloads = list(payloads)
        self.calls: list[dict] = []

    async def generate_json(
        self, *, system: str, user: str, schema: dict, max_tokens: int = 16000, deadline=None, hint=None
    ) -> ProviderResult:
        self.calls.append({"system": system, "user": user, "schema": schema, "deadline": deadline, "hint": hint})
        item = self.payloads.pop(0)
        if isinstance(item, ProviderError):
            raise item
        return ProviderResult(data=item, input_tokens=100, output_tokens=50, model=self.model)


@pytest.fixture
async def app(registry):
    engine = create_async_engine("sqlite+aiosqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    async with engine.begin() as conn:
        await conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)

    async def _db() -> AsyncIterator[AsyncSession]:
        async with maker() as s:
            await s.execute(__import__("sqlalchemy").text("PRAGMA foreign_keys=ON"))
            yield s

    application = create_app()
    application.dependency_overrides[get_db] = _db
    application.state.registry = registry
    application.state.provider = NullProvider()
    limiter.reset()
    outbox.messages.clear()
    yield application
    await engine.dispose()


@pytest.fixture
async def client(app) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def signup(client: httpx.AsyncClient, email: str = "ada@example.com", password: str = "correct-horse-9"):
    r = await client.post("/v1/auth/signup", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    return r.json()


def bearer(tokens: dict) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}
