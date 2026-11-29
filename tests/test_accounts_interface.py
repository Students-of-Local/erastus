"""The account reader slot is read-only: no method that moves money or deletes anything."""

import inspect

from erastus.finance.accounts import interface as I

FORBIDDEN = ("pay", "transfer", "send", "submit", "delete")
PROTOCOLS = [I.AccountReader, I.CredentialStore, I.ReauthFlow]


def _methods(cls):
    return [n for n, v in vars(cls).items() if callable(v) and not n.startswith("_")]


def test_no_write_methods_except_keyring_delete():
    for proto in PROTOCOLS:
        for name in _methods(proto):
            for bad in FORBIDDEN:
                if bad in name.lower():
                    assert (proto, name) == (I.CredentialStore, "delete"), f"{proto.__name__}.{name}"


def test_reader_surface_is_exactly_read_methods():
    assert sorted(_methods(I.AccountReader)) == ["balances", "list_accounts", "transactions"]
    assert sorted(_methods(I.CredentialStore)) == ["delete", "get", "put"]


def test_reauth_never_takes_a_password_or_code():
    for name in _methods(I.ReauthFlow):
        params = inspect.signature(getattr(I.ReauthFlow, name)).parameters
        for p in params:
            assert not any(w in p.lower() for w in ("password", "code", "secret", "otp")), f"{name}({p})"


def test_transaction_fields():
    fields = list(I.Transaction.__dataclass_fields__)
    assert fields == ["date", "amount_cents", "description", "category", "account_id"]
    assert issubclass(I.SessionExpired, Exception)
