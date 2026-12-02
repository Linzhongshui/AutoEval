"""创建人筛选（只看我/所有人）与列表元数据的契约和真实 PostgreSQL 验收。"""

import asyncio
import os
import uuid
from datetime import UTC, datetime

import asyncpg
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from autoeval.catalog.models import TestConfigVersion
from autoeval.entrypoints.api import create_app
from autoeval.identity.guards import Principal, owner_labels
from autoeval.infrastructure.config import Settings, get_settings
from autoeval.infrastructure.models import Base, EvaluationRun, RunEvent, RunSnapshot


def test_owner_labels_cover_actor_and_legacy_login():
    principal = Principal(
        id="1",
        provider="gitcode",
        login="alice",
        display_name="Alice",
        email=None,
        avatar_url=None,
        role="user",
    )
    # 历史数据只记录了 login，新数据记录 provider:login，两者都视为本人。
    assert owner_labels(principal) == ["alice", "gitcode:alice"]


def test_list_endpoints_expose_mine_filter_and_owner_metadata():
    schema = create_app(Settings(environment="test", auth_mode="local")).openapi()
    for path, model in [
        ("/api/autoeval/v1/test-configs", "ConfigListItem"),
        ("/api/autoeval/v1/evaluation-tasks", "TaskListItem"),
        ("/api/autoeval/v1/reports", "ReportView"),
    ]:
        parameters = {item["name"] for item in schema["paths"][path]["get"]["parameters"]}
        assert "mine" in parameters
        properties = schema["components"]["schemas"][model]["properties"]
        assert {"created_by", "created_at", "updated_at"} <= set(properties)


async def _create_database(database: str) -> None:
    source = make_url(get_settings().database_url.get_secret_value())
    admin = await asyncpg.connect(
        host=source.host,
        port=source.port or 5432,
        user=source.username,
        password=source.password,
        database=source.database,
    )
    try:
        await admin.execute(f'CREATE DATABASE "{database}"')
    finally:
        await admin.close()


@pytest.mark.skipif(not os.getenv("AE_INFRA_TEST"), reason="Explicit PostgreSQL acceptance required")
def test_owner_filter_and_metadata_on_config_and_task_lists():
    database = "autoeval_owner_test_" + uuid.uuid4().hex
    asyncio.run(_create_database(database))
    source = make_url(get_settings().database_url.get_secret_value())
    settings = get_settings().model_copy(
        update={
            "database_url": SecretStr(
                source.set(database=database).render_as_string(hide_password=False)
            ),
            "environment": "test",
            "auth_mode": "local",
        }
    )
    engine = create_async_engine(settings.database_url.get_secret_value())
    other_config_key = "other-" + uuid.uuid4().hex
    owner_run_id = uuid.uuid4()
    other_run_id = uuid.uuid4()
    legacy_run_id = uuid.uuid4()

    async def setup():
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            sessions = async_sessionmaker(engine, expire_on_commit=False)
            async with sessions() as session, session.begin():
                session.add(
                    TestConfigVersion(
                        config_key=other_config_key,
                        display_name="他人配置",
                        version=1,
                        version_label="v1",
                        kind="custom",
                        content_hash="0" * 64,
                        created_by="gitcode:other-user",
                    )
                )
                for run_id, created_by in [
                    (owner_run_id, "local:local-operator"),
                    (legacy_run_id, "local-operator"),
                    (other_run_id, "gitcode:other-user"),
                ]:
                    session.add(
                        EvaluationRun(
                            id=run_id,
                            trigger_scope="local-operator:evaluation",
                            idempotency_key="owner-" + run_id.hex,
                            request_hash="a" * 64,
                            run_mode="exploration",
                            created_by=created_by,
                            created_at=datetime(2024, 1, 1, tzinfo=UTC),
                        )
                    )
                    session.add(
                        RunSnapshot(
                            run_id=run_id,
                            schema_version="planned-run.v1",
                            canonical_body={
                                "execution_origin": "real",
                                "remote_model": "owner-filter-model",
                                "resource_kind": "docker_local",
                                "inputs": {"tasks": [{"dataset": "GPQA"}]},
                            },
                            sha256="b" * 64,
                        )
                    )
                await session.flush()
                session.add(
                    RunEvent(
                        run_id=owner_run_id,
                        seq=1,
                        type="completed",
                        body={},
                        created_at=datetime(2024, 1, 2, tzinfo=UTC),
                    )
                )
        finally:
            await engine.dispose()

    asyncio.run(setup())
    config_key = "owner-" + uuid.uuid4().hex
    payload = {
        "config_key": config_key,
        "display_name": "我的配置",
        "version_label": "v1",
        "expected_version": 0,
        "items": {
            "GPQA": {"output": 100, "concurrency": 1, "temperature": 0.5, "top_p": 1, "scope": "全量"}
        },
    }
    with TestClient(create_app(settings)) as client:
        created = client.post("/api/autoeval/v1/test-configs", json=payload)
        assert created.status_code == 201, created.text
        assert created.json()["data"]["created_by"] == "local:local-operator"

        mine = client.get("/api/autoeval/v1/test-configs?limit=200&mine=true").json()["data"]
        assert {row["config_key"] for row in mine} == {config_key}
        assert {"created_by", "created_at", "updated_at"} <= set(mine[0])

        everyone = client.get("/api/autoeval/v1/test-configs?limit=200").json()["data"]
        others = [row for row in everyone if row["config_key"] == other_config_key]
        assert others and others[0]["created_by"] == "gitcode:other-user"

        mine_tasks = client.get("/api/autoeval/v1/evaluation-tasks?limit=50&mine=true").json()
        assert {row["id"] for row in mine_tasks["data"]} == {
            str(owner_run_id),
            str(legacy_run_id),
        }
        assert mine_tasks["statistics"]["total"] == 2
        owner_row = next(row for row in mine_tasks["data"] if row["id"] == str(owner_run_id))
        assert owner_row["created_by"] == "local:local-operator"
        assert owner_row["updated_at"].startswith("2024-01-02")
        assert owner_row["created_at"].startswith("2024-01-01")

        all_tasks = client.get("/api/autoeval/v1/evaluation-tasks?limit=50").json()
        assert all_tasks["statistics"]["total"] == 3
        assert {row["id"] for row in all_tasks["data"]} >= {str(other_run_id)}
