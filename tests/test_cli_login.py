"""Tests for ``garmin-mcp login`` token persistence."""

from __future__ import annotations

import argparse
import sys
import types
from pathlib import Path
from typing import Any

import pytest

from garmin_mcp import cli


class _FakeInnerClient:
    def __init__(self) -> None:
        self.dumped_to: list[str] = []

    def dump(self, path: str) -> None:
        self.dumped_to.append(path)


class _FakeGarmin:
    login_result: Any = (None, None)
    last: _FakeGarmin | None = None

    def __init__(self, email: str, password: str, return_on_mfa: bool = False) -> None:
        self.return_on_mfa = return_on_mfa
        self.client = _FakeInnerClient()
        self.resumed_with: str | None = None
        _FakeGarmin.last = self

    def login(self, tokenstore: str | None = None) -> Any:
        # Mirrors garminconnect 0.3.x with return_on_mfa=True: credentials are
        # accepted, but the tokenstore is NOT written by login() itself.
        return type(self).login_result

    def resume_login(self, client_state: Any, mfa_code: str) -> Any:
        self.resumed_with = mfa_code
        return (None, None)


@pytest.fixture
def fake_garmin(monkeypatch: pytest.MonkeyPatch) -> type[_FakeGarmin]:
    module = types.ModuleType("garminconnect")
    module.Garmin = _FakeGarmin  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "garminconnect", module)
    _FakeGarmin.last = None
    _FakeGarmin.login_result = (None, None)
    return _FakeGarmin


def _args(tmp_path: Path) -> argparse.Namespace:
    return argparse.Namespace(email="user@example.com", password="pw", token_dir=str(tmp_path))


def test_login_without_mfa_persists_tokens(fake_garmin: type[_FakeGarmin], tmp_path: Path) -> None:
    cli.cmd_login(_args(tmp_path))

    assert fake_garmin.last is not None
    assert fake_garmin.last.return_on_mfa is True
    assert fake_garmin.last.resumed_with is None
    assert fake_garmin.last.client.dumped_to == [str(tmp_path)]


def test_login_with_mfa_persists_tokens(
    fake_garmin: type[_FakeGarmin], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_garmin.login_result = ("needs_mfa", {"state": "opaque"})
    monkeypatch.setattr("builtins.input", lambda _prompt="": "123456")

    cli.cmd_login(_args(tmp_path))

    assert fake_garmin.last is not None
    assert fake_garmin.last.resumed_with == "123456"
    assert fake_garmin.last.client.dumped_to == [str(tmp_path)]
