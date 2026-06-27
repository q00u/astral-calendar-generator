"""Tests for the include/exclude resolution logic in astral_calendar_gen.

These lock in the "exclude always wins" design decided on explicitly --
see the README's Filter examples section.
"""

import astral_calendar_gen as acg


def test_no_filters_includes_everything():
    assert acg.resolve_included_tags(None, None) == acg.ALL_TAGS


def test_include_category_expands_to_subtypes():
    result = acg.resolve_included_tags(['season'], None)
    assert result == set(acg.SEASON_SUBTYPES)


def test_exclude_category_removes_subtypes():
    result = acg.resolve_included_tags(None, ['season'])
    assert result == {acg.EVENT_MOON}


def test_include_specific_subtype_only():
    result = acg.resolve_included_tags(['solstice'], None)
    assert result == {acg.EVENT_SOLSTICE}


def test_exclude_wins_broad_include_specific_exclude():
    """--include season --exclude solstice -> everything in season except solstice."""
    result = acg.resolve_included_tags(['season'], ['solstice'])
    assert result == {acg.EVENT_EQUINOX,
                      acg.EVENT_PERIHELION, acg.EVENT_APHELION}


def test_exclude_wins_specific_include_broad_exclude():
    """--include solstice --exclude season -> exclude wins entirely, nothing included.
    This is the asymmetric case discussed at length -- exclude always wins
    on overlap, even when include named something more specific."""
    result = acg.resolve_included_tags(['solstice'], ['season'])
    assert result == set()


def test_include_and_exclude_same_tag_cancels_out():
    result = acg.resolve_included_tags(['moon'], ['moon'])
    assert result == set()


def test_describe_filters_none_when_everything_included():
    messages = {}
    assert acg.describe_filters(messages, acg.ALL_TAGS) is None


def test_describe_filters_prefers_shorter_include_side():
    messages = {}
    included = {acg.EVENT_SOLSTICE}
    desc = acg.describe_filters(messages, included)
    assert desc == "Only Solstice"


def test_describe_filters_prefers_shorter_exclude_side():
    messages = {}
    included = acg.ALL_TAGS - {acg.EVENT_MOON}
    desc = acg.describe_filters(messages, included)
    assert desc == "Excluding Moon"


def test_describe_filters_empty_set_is_flagged():
    messages = {}
    assert acg.describe_filters(messages, set()) == 'NOTHING SELECTED'
