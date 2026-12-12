from unittest.mock import Mock

from nexus_iq.core.database import set_tenant_context


def test_tenant_context_uses_bound_parameters() -> None:
    session = Mock()
    set_tenant_context(session, user_id="11111111-1111-4111-8111-111111111111", organization_id="22222222-2222-4222-8222-222222222222")
    assert session.execute.call_count == 2
    first_call = session.execute.call_args_list[0]
    assert "set_config('app.current_user_id'" in str(first_call.args[0])
    assert first_call.args[1]["user_id"] == "11111111-1111-4111-8111-111111111111"
    second_call = session.execute.call_args_list[1]
    assert second_call.args[1]["organization_id"] == "22222222-2222-4222-8222-222222222222"


def test_user_context_can_be_set_before_organization_selection() -> None:
    session = Mock()
    set_tenant_context(session, user_id="11111111-1111-4111-8111-111111111111")
    assert session.execute.call_count == 1
