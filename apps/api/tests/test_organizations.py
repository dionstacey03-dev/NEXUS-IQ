from nexus_iq.api.routes.organizations import make_slug


def test_make_slug_normalizes_workspace_name() -> None:
    assert make_slug("Northstar Studio & Co.") == "northstar-studio-co"


def test_make_slug_handles_non_latin_or_symbol_only_name() -> None:
    assert make_slug("東京") == "workspace"


def test_workspace_currency_defaults_to_lkr_and_accepts_iso_code() -> None:
    from nexus_iq.api.routes.organizations import OrganizationCreate
    assert OrganizationCreate(name='Northstar Studio').currency == 'LKR'
    assert OrganizationCreate(name='Northstar Studio', currency='USD').currency == 'USD'


def test_workspace_currency_rejects_invalid_codes() -> None:
    import pytest
    from pydantic import ValidationError

    from nexus_iq.api.routes.organizations import OrganizationCreate, OrganizationSettingsUpdate
    with pytest.raises(ValidationError):
        OrganizationCreate(name='Northstar Studio', currency='usd')
    with pytest.raises(ValidationError):
        OrganizationSettingsUpdate(currency='US')
