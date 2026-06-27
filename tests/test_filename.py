"""Tests for build_default_filename: years, timezone shortening, language
suffix, and filter suffix selection."""

import astral_calendar_gen as acg


def test_single_year_no_range_dash():
    name = acg.build_default_filename(
        2026, 2026, 'America/Los_Angeles', acg.ALL_TAGS)
    assert name == 'astral-calendar_2026_Los_Angeles.ics'


def test_year_range():
    name = acg.build_default_filename(
        2026, 2036, 'America/Los_Angeles', acg.ALL_TAGS)
    assert name == 'astral-calendar_2026-2036_Los_Angeles.ics'


def test_timezone_uses_only_final_segment():
    name = acg.build_default_filename(
        2026, 2026, 'Europe/London', acg.ALL_TAGS)
    assert '_London' in name
    name2 = acg.build_default_filename(
        2026, 2026, 'America/Argentina/Buenos_Aires', acg.ALL_TAGS)
    assert '_Buenos_Aires' in name2


def test_english_gets_no_language_suffix():
    name = acg.build_default_filename(
        2026, 2026, 'UTC', acg.ALL_TAGS, language='en')
    assert '_en' not in name


def test_non_english_gets_language_suffix():
    name = acg.build_default_filename(
        2026, 2026, 'UTC', acg.ALL_TAGS, language='es')
    assert name.endswith('_es.ics')


def test_no_filter_suffix_when_everything_included():
    name = acg.build_default_filename(2026, 2026, 'UTC', acg.ALL_TAGS)
    assert 'only' not in name and 'no-' not in name


def test_only_prefix_when_included_side_is_smaller():
    included = {acg.EVENT_SOLSTICE, acg.EVENT_EQUINOX}
    name = acg.build_default_filename(2026, 2026, 'UTC', included)
    assert '_only-equ-sol' in name  # alphabetical


def test_no_prefix_when_excluded_side_is_smaller():
    included = acg.ALL_TAGS - {acg.EVENT_MOON}
    name = acg.build_default_filename(2026, 2026, 'UTC', included)
    assert '_no-moon' in name


def test_filter_suffix_is_order_independent():
    """Equivalent filters (regardless of --include/--exclude order typed on
    the command line) must always resolve to the identical filename."""
    a = acg.build_default_filename(
        2026, 2026, 'UTC', {acg.EVENT_SOLSTICE, acg.EVENT_EQUINOX})
    b = acg.build_default_filename(
        2026, 2026, 'UTC', {acg.EVENT_EQUINOX, acg.EVENT_SOLSTICE})
    assert a == b
