import importlib.util
from pathlib import Path
from unittest.mock import Mock


def _load_member_delete_migration():
    migration_path = (
        Path(__file__).parents[1]
        / "migrations"
        / "versions"
        / "0007_member_delete_policy.py"
    )
    spec = importlib.util.spec_from_file_location("member_delete_policy", migration_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_member_delete_policy_is_scoped_to_the_current_workspace(monkeypatch) -> None:
    migration = _load_member_delete_migration()
    connection = Mock()
    monkeypatch.setattr(migration.op, "get_bind", lambda: connection)

    migration.upgrade()

    statement = connection.exec_driver_sql.call_args.args[0]
    assert "CREATE POLICY members_delete ON organization_members" in statement
    assert "FOR DELETE" in statement
    assert "app.current_org_id" in statement


def test_member_delete_policy_can_be_removed(monkeypatch) -> None:
    migration = _load_member_delete_migration()
    connection = Mock()
    monkeypatch.setattr(migration.op, "get_bind", lambda: connection)

    migration.downgrade()

    statement = connection.exec_driver_sql.call_args.args[0]
    assert statement == "DROP POLICY IF EXISTS members_delete ON organization_members"
