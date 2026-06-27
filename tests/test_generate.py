"""End-to-end tests for generate(): produces a valid .ics, UID stability,
no DTEND/VTIMEZONE, quiet mode, and cache-readonly."""

from icalendar import Calendar

import astral_calendar_gen as acg


def _generate(isolated_cwd, translations, mock_urlopen, **overrides):
    kwargs = dict(
        start_year=2025,
        end_year=2025,
        timezone_str='UTC',
        cache_path=str(isolated_cwd / 'cache.json'),
        translations=translations,
        language='en',
    )
    kwargs.update(overrides)
    return acg.generate(**kwargs)


def test_generate_produces_parseable_calendar(isolated_cwd, translations, mock_urlopen):
    filename = _generate(isolated_cwd, translations, mock_urlopen,
                         output_filename=str(isolated_cwd / 'out.ics'))
    cal = Calendar.from_ical((isolated_cwd / filename).read_bytes())
    events = list(cal.walk('VEVENT'))
    # 2 moon + 4 season, from the synthetic fixture data
    assert len(events) == 6


def test_events_have_no_dtend_or_vtimezone(isolated_cwd, translations, mock_urlopen):
    """Regression: all-day events should specify no DTEND (defaults to a
    1-day event per RFC 5545) rather than DTEND == DTSTART, and there
    should be no VTIMEZONE component since nothing references a TZID."""
    filename = _generate(isolated_cwd, translations, mock_urlopen,
                         output_filename=str(isolated_cwd / 'out.ics'))
    cal = Calendar.from_ical((isolated_cwd / filename).read_bytes())
    assert not cal.walk('VTIMEZONE')
    for event in cal.walk('VEVENT'):
        assert event.get('dtend') is None


def test_uids_are_stable_across_separate_runs(isolated_cwd, translations, mock_urlopen):
    f1 = _generate(isolated_cwd, translations, mock_urlopen,
                   output_filename=str(isolated_cwd / 'run1.ics'))
    f2 = _generate(isolated_cwd, translations, mock_urlopen,
                   output_filename=str(isolated_cwd / 'run2.ics'))
    uids1 = sorted(str(e['uid']) for e in Calendar.from_ical(
        (isolated_cwd / f1).read_bytes()).walk('VEVENT'))
    uids2 = sorted(str(e['uid']) for e in Calendar.from_ical(
        (isolated_cwd / f2).read_bytes()).walk('VEVENT'))
    assert uids1 == uids2


def test_calendar_name_reflects_timezone_and_filters(isolated_cwd, translations, mock_urlopen):
    filename = _generate(isolated_cwd, translations, mock_urlopen,
                         output_filename=str(isolated_cwd / 'out.ics'),
                         include_types=['moon'])
    cal = Calendar.from_ical((isolated_cwd / filename).read_bytes())
    name = str(cal.get('x-wr-calname'))
    assert 'UTC' in name
    assert 'Moon' in name


def test_quiet_suppresses_routine_output(isolated_cwd, translations, mock_urlopen, capsys):
    _generate(isolated_cwd, translations, mock_urlopen,
              output_filename=str(isolated_cwd / 'out.ics'), quiet=True)
    captured = capsys.readouterr()
    assert captured.out == ''


def test_cache_readonly_never_writes_cache_file(isolated_cwd, translations, mock_urlopen):
    cache_path = isolated_cwd / 'cache.json'
    _generate(isolated_cwd, translations, mock_urlopen,
              cache_path=str(cache_path),
              output_filename=str(isolated_cwd / 'out.ics'),
              cache_readonly=True)
    assert not cache_path.exists()
    assert not (isolated_cwd / 'cache.json.gz').exists()


def test_perihelion_survives_full_pipeline(isolated_cwd, translations, mock_urlopen):
    """The perihelion/aphelion translation regression, checked at the level
    a user would actually notice it: the text inside the generated file."""
    filename = _generate(isolated_cwd, translations, mock_urlopen,
                         output_filename=str(isolated_cwd / 'out.ics'),
                         include_types=['perihelion', 'aphelion'])
    content = (isolated_cwd / filename).read_text(encoding='utf-8')
    assert 'Perihelion' in content
    assert 'Aphelion' in content


def test_second_run_reuses_cache_without_refetching(isolated_cwd, translations, mock_urlopen):
    cache_path = isolated_cwd / 'cache.json'
    _generate(isolated_cwd, translations, mock_urlopen, cache_path=str(cache_path),
              output_filename=str(isolated_cwd / 'out1.ics'))
    mock_urlopen.clear()
    _generate(isolated_cwd, translations, mock_urlopen, cache_path=str(cache_path),
              output_filename=str(isolated_cwd / 'out2.ics'))
    assert mock_urlopen == []  # no network calls on the second run -- served from cache
