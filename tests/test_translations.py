"""Tests for load_translations, deep_merge, and the event-name lookups."""

import json

import pytest

import astral_calendar_gen as acg


def test_load_translations_base_english():
    translations, resolved = acg.load_translations('en')
    assert resolved == 'en'
    assert translations['calendar']['name'] == 'Astral Calendar'


def test_load_translations_missing_language_falls_back(capsys):
    translations, resolved = acg.load_translations('xx')
    assert resolved == 'en'
    captured = capsys.readouterr()
    assert 'xx' in captured.out


def test_load_translations_overlay_merges_over_english(tmp_path, monkeypatch):
    monkeypatch.setattr(acg, 'TRANSLATIONS_DIR', tmp_path)
    (tmp_path / 'en.json').write_text(json.dumps({
        "event_names": {"new_moon": "New Moon"},
        "emoji": {"new_moon": "\U0001F311"},
        "calendar": {"name": "Astral Calendar"},
        "messages": {"generating": "Generating..."},
    }))
    (tmp_path / 'es.json').write_text(json.dumps({
        "event_names": {"new_moon": "Luna Nueva"},
        "calendar": {"name": "Calendario Astral"},
    }))

    translations, resolved = acg.load_translations('es')
    assert resolved == 'es'
    # Overridden key picks up the overlay...
    assert translations['event_names']['new_moon'] == 'Luna Nueva'
    assert translations['calendar']['name'] == 'Calendario Astral'
    # ...but keys the overlay didn't touch still fall back to English.
    assert translations['emoji']['new_moon'] == '\U0001F311'
    assert translations['messages']['generating'] == 'Generating...'


def test_load_translations_missing_en_json_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(acg, 'TRANSLATIONS_DIR', tmp_path)
    with pytest.raises(FileNotFoundError):
        acg.load_translations('en')


def test_moon_phase_name_known_phase(translations):
    name = acg.moon_phase_name('New Moon', translations)
    assert 'New Moon' in name


def test_moon_phase_name_unknown_phase_passthrough(translations):
    assert acg.moon_phase_name(
        'Mystery Phase', translations) == 'Mystery Phase'


@pytest.mark.parametrize('month', [3, 9])
def test_equinox_name_depends_on_month(translations, month):
    name = acg.seasonal_event_name('Equinox', month, translations)
    assert 'Equinox' in name


@pytest.mark.parametrize('phenom,month', [
    ('Perihelion', 1),    # the actual month Perihelion occurs in
    ('Perihelion', 12),   # a different month -- must not matter
    ('Aphelion', 7),
    ('Aphelion', 1),
])
def test_perihelion_aphelion_name_independent_of_month(translations, phenom, month):
    """Regression test: perihelion/aphelion translation must not depend on
    month at all. A previous version keyed these on (phenom, None) while
    always being called with the real month, so the lookup never matched
    and these silently lost their translation/emoji."""
    name = acg.seasonal_event_name(phenom, month, translations)
    assert phenom in name
    # Confirm it's not just the bare passthrough -- the emoji prefix proves
    # the translation lookup actually matched rather than falling through.
    assert name != phenom
