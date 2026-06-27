"""CLI-level tests for main(): discovery flag combination, the
equals-sign flag-detection fix, and the intentional "validation always
runs, even with a discovery flag" design (confirmed explicitly -- this
lets a discovery flag double as a dry-run argument validator)."""

import pytest

import astral_calendar_gen as acg


def test_multiple_discovery_flags_all_run_together(run_cli, capsys):
    """Regression: these were briefly an elif chain where only the
    highest-priority flag would print. They should all run, in priority
    order (--search-timezones, --list, --detected, --version)."""
    run_cli(['--search-timezones', 'UTC', '--list',
            'languages', '--detected', '--version'])
    out = capsys.readouterr().out
    assert 'UTC' in out
    assert 'Supported languages:' in out
    assert 'Detected timezone:' in out
    assert acg.VERSION in out


def test_discovery_priority_order(run_cli, capsys):
    run_cli(['--detected', '--version'])
    out = capsys.readouterr().out
    assert out.index('Detected timezone:') < out.index(acg.VERSION)


def test_no_ignored_notice_when_only_discovery_flag_given(run_cli, capsys):
    run_cli(['--version'])
    out = capsys.readouterr().out
    assert 'Ignoring' not in out


def test_ignored_notice_names_the_generation_flags(run_cli, capsys):
    run_cli(['--version', '-s', '2030'])
    out = capsys.readouterr().out
    assert 'Ignoring' in out
    assert '-s' in out


def test_equals_sign_form_is_detected_as_a_given_flag(run_cli, capsys):
    """Regression: `--start_year=2026` (single token) previously wasn't
    recognized as the same flag as `--start_year 2026` (two tokens)."""
    run_cli(['--start_year=2026', '--detected'])
    out = capsys.readouterr().out
    assert '--start_year' in out


def test_validation_runs_even_with_a_discovery_flag(run_cli, capsys):
    """This is intentional, not a bug: any discovery flag can double as a
    dry-run validator for the other arguments. A start_year > end_year
    error must still fire, and --version's own output must NOT appear,
    since parser.error() exits before the discovery dispatch is reached."""
    with pytest.raises(SystemExit):
        run_cli(['--version', '-s', '2030', '-e', '2020'])
    err = capsys.readouterr().err
    assert 'Start year cannot be greater than end year' in err


def test_invalid_timezone_still_errors_with_discovery_flag(run_cli, capsys):
    with pytest.raises(SystemExit):
        run_cli(['--detected', '-tz', 'Not/A_Real_Zone'])
    err = capsys.readouterr().err
    assert 'Invalid timezone' in err


def test_conflicting_include_exclude_same_type_errors(run_cli, capsys):
    with pytest.raises(SystemExit):
        run_cli(['--include', 'moon', '--exclude', 'moon'])
    err = capsys.readouterr().err
    assert 'Cannot include and exclude' in err


def test_full_cli_run_produces_a_calendar_file(run_cli, mock_urlopen, isolated_cwd):
    run_cli(['-s', '2025', '-e', '2025', '--include', 'moon', '-tz', 'UTC',
             '-o', 'out.ics'])
    assert (isolated_cwd / 'out.ics').exists()
