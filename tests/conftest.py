"""Shared pytest fixtures for the astral calendar generator test suite."""

import json
import sys

import pytest

import astral_calendar_gen as acg

# ---------------------------------------------------------------------------
# Synthetic USNO API data. Deliberately small and hand-crafted (rather than
# the full 1700-2100 cache) so each test's expected output is easy to read
# and reason about directly in the test itself.
# ---------------------------------------------------------------------------


def _moon_payload(year):
    return {
        "phasedata": [
            {"phase": "New Moon", "year": year,
                "month": 1, "day": 6, "time": "06:00"},
            {"phase": "Full Moon", "year": year,
                "month": 1, "day": 20, "time": "12:00"},
        ]
    }


def _season_payload(year):
    return {
        "data": [
            {"phenom": "Solstice", "year": year,
                "month": 6, "day": 21, "time": "10:00"},
            {"phenom": "Equinox", "year": year,
                "month": 3, "day": 20, "time": "08:00"},
            # Perihelion in January is the exact case that regressed before --
            # its translation lookup must not depend on a specific month.
            {"phenom": "Perihelion", "year": year,
                "month": 1, "day": 3, "time": "00:00"},
            {"phenom": "Aphelion", "year": year,
                "month": 7, "day": 4, "time": "00:00"},
        ]
    }


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def read(self):
        return json.dumps(self._payload).encode()


def _make_fake_urlopen(call_log=None):
    def fake_urlopen(url, timeout=60):
        if call_log is not None:
            call_log.append(url)
        year = int(url.rsplit('=', 1)[-1])
        if 'moon' in url:
            return _FakeResponse(_moon_payload(year))
        return _FakeResponse(_season_payload(year))
    return fake_urlopen


@pytest.fixture
def call_log():
    """List that records every URL `urlopen` was called with."""
    return []


@pytest.fixture
def mock_urlopen(monkeypatch, call_log):
    """Replace urlopen with a fake that returns small, deterministic
    moon/season payloads instead of hitting the real USNO API. Returns the
    call_log list so tests can assert on which years actually triggered a
    network call (e.g. to confirm cache hits avoid re-fetching)."""
    monkeypatch.setattr(acg, 'urlopen', _make_fake_urlopen(call_log))
    return call_log


@pytest.fixture
def isolated_cwd(tmp_path, monkeypatch):
    """Run the test inside an empty temp directory, so cache/output files
    default to isolated locations instead of cluttering the real repo."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def translations():
    """The real English translations, loaded once per test."""
    data, _ = acg.load_translations('en')
    return data


@pytest.fixture
def messages(translations):
    return translations.get('messages', {})


@pytest.fixture
def run_cli(monkeypatch, isolated_cwd):
    """Run main() with a given argv list, isolated from the real cwd."""
    def _run(argv):
        monkeypatch.setattr(sys, 'argv', ['astral_calendar_gen.py', *argv])
        acg.main()
    return _run
