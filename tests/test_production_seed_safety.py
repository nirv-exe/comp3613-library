from importlib import import_module
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models.room import Room
from app.models.user import User


def test_production_seed_creates_rooms_without_demo_users(
    test_engine, monkeypatch
):
    seed_module = import_module("app.seed")
    monkeypatch.setattr(seed_module, "engine", test_engine)
    monkeypatch.setattr(seed_module, "ensure_db_and_tables", lambda: None)
    monkeypatch.setattr(
        seed_module,
        "get_settings",
        lambda: SimpleNamespace(env="production"),
    )

    seed_module.seed()
    seed_module.seed()

    with Session(test_engine) as session:
        assert session.exec(select(User)).all() == []
        room_names = {room.name for room in session.exec(select(Room)).all()}

    assert room_names == {"Workshop A", "Workshop B", "Seminar Pod"}


def test_production_seed_refuses_database_reset(monkeypatch):
    seed_module = import_module("app.seed")
    drop_all = Mock()
    monkeypatch.setattr(seed_module, "drop_all", drop_all)
    monkeypatch.setattr(
        seed_module,
        "get_settings",
        lambda: SimpleNamespace(env="production"),
    )

    with pytest.raises(RuntimeError, match="disabled in production"):
        seed_module.seed(reset=True)

    drop_all.assert_not_called()


def test_cli_init_refuses_database_reset_in_production(monkeypatch):
    config = import_module("app.config")
    database = import_module("app.database")
    cli = import_module("app.cli")
    drop_all = Mock()
    monkeypatch.setattr(
        config,
        "get_settings",
        lambda: SimpleNamespace(env="production"),
    )
    monkeypatch.setattr(database, "drop_all", drop_all)

    with pytest.raises(SystemExit, match="Database reset is disabled in production"):
        cli.cmd_init(SimpleNamespace(drop=True, seed=True))

    drop_all.assert_not_called()


def test_cli_init_masks_database_credentials_and_seed_output(
    monkeypatch, capsys
):
    config = import_module("app.config")
    database = import_module("app.database")
    seed_module = import_module("app.seed")
    cli = import_module("app.cli")
    monkeypatch.setattr(
        config,
        "get_settings",
        lambda: SimpleNamespace(
            database_uri="postgresql://deploy:only-for-test@db.example/library"
        ),
    )
    monkeypatch.setattr(database, "ensure_db_and_tables", lambda: None)
    monkeypatch.setattr(seed_module, "seed", lambda reset=False: None)

    cli.cmd_init(SimpleNamespace(drop=False, seed=True))
    output = capsys.readouterr().out

    assert "only-for-test" not in output
    assert "deploy:****@db.example/library" in output
    assert "API login:" not in output


def test_ops_demo_seed_is_blocked_in_production(monkeypatch):
    server_config = import_module("app.routers.server_config")
    monkeypatch.setattr(
        server_config,
        "get_settings",
        lambda: SimpleNamespace(env="production"),
    )

    with pytest.raises(RuntimeError, match="disabled in production"):
        server_config._seed_demo_users()


def test_production_environment_cannot_be_switched_to_development(monkeypatch):
    config = import_module("app.config")
    monkeypatch.setattr(
        config,
        "get_settings",
        lambda: SimpleNamespace(env="production"),
    )

    with pytest.raises(ValueError, match="cannot switch to development"):
        config.set_runtime_env("development")


def test_public_landing_page_does_not_display_demo_accounts(monkeypatch):
    seed_module = import_module("app.seed")
    app = import_module("app.main").app
    monkeypatch.setattr(seed_module, "seed", lambda reset=False: None)

    with TestClient(app) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "coord@example.com" not in response.text
    assert "admin@example.com" not in response.text
