"""Tests for load_cache/save_cache: round-tripping, and the format-switch
data-loss regression (toggling --no-compress-cache between runs)."""

import gzip
import json

import astral_calendar_gen as acg


def _sample_cache():
    return {
        'moon': {'2025': {'phasedata': [{'phase': 'New Moon'}]}},
        'season': {'2025': {'data': [{'phenom': 'Solstice'}]}},
    }


def test_round_trip_compressed(isolated_cwd, messages):
    cache_path = isolated_cwd / 'cache.json'
    acg.save_cache(_sample_cache(), str(cache_path), compress=True)
    loaded = acg.load_cache(messages, str(cache_path))
    assert loaded['moon']['2025']['phasedata'][0]['phase'] == 'New Moon'


def test_round_trip_uncompressed(isolated_cwd, messages):
    cache_path = isolated_cwd / 'cache.json'
    acg.save_cache(_sample_cache(), str(cache_path), compress=False)
    assert cache_path.exists()
    loaded = acg.load_cache(messages, str(cache_path))
    assert loaded['season']['2025']['data'][0]['phenom'] == 'Solstice'


def test_save_compressed_removes_stale_plain_file(isolated_cwd, messages):
    cache_path = isolated_cwd / 'cache.json'
    acg.save_cache(_sample_cache(), str(cache_path), compress=False)
    assert cache_path.exists()
    acg.save_cache(_sample_cache(), str(cache_path), compress=True)
    assert not cache_path.exists()
    assert (isolated_cwd / 'cache.json.gz').exists()


def test_save_uncompressed_removes_stale_gz_file(isolated_cwd, messages):
    cache_path = isolated_cwd / 'cache.json'
    acg.save_cache(_sample_cache(), str(cache_path), compress=True)
    assert (isolated_cwd / 'cache.json.gz').exists()
    acg.save_cache(_sample_cache(), str(cache_path), compress=False)
    assert not (isolated_cwd / 'cache.json.gz').exists()
    assert cache_path.exists()


def test_switching_formats_never_loses_years(isolated_cwd, messages):
    """Regression test: this exact sequence previously lost years 2027-2028
    when switching from compressed -> uncompressed -> compressed again,
    because load_cache only ever read one of the two possible files."""
    cache_path = isolated_cwd / 'cache.json'

    cache = acg.load_cache(messages, str(cache_path))
    cache['moon']['2025'] = {'year': 2025}
    cache['moon']['2026'] = {'year': 2026}
    acg.save_cache(cache, str(cache_path), compress=True)

    cache = acg.load_cache(messages, str(cache_path))
    cache['moon']['2027'] = {'year': 2027}
    cache['moon']['2028'] = {'year': 2028}
    acg.save_cache(cache, str(cache_path), compress=False)

    cache = acg.load_cache(messages, str(cache_path))
    cache['moon']['2029'] = {'year': 2029}
    acg.save_cache(cache, str(cache_path), compress=True)

    final = acg.load_cache(messages, str(cache_path))
    assert sorted(final['moon'].keys()) == [
        '2025', '2026', '2027', '2028', '2029']


def test_load_cache_merges_both_formats_if_both_exist(isolated_cwd, messages):
    cache_path = isolated_cwd / 'cache.json'
    cache_path.write_text(json.dumps({'moon': {'2020': {}}, 'season': {}}))
    with gzip.open(str(cache_path) + '.gz', 'wt') as f:
        json.dump({'moon': {'2021': {}}, 'season': {}}, f)

    loaded = acg.load_cache(messages, str(cache_path))
    assert sorted(loaded['moon'].keys()) == ['2020', '2021']


def test_load_cache_missing_file_returns_empty_structure(isolated_cwd, messages):
    loaded = acg.load_cache(messages, str(
        isolated_cwd / 'does_not_exist.json'))
    assert loaded == {'moon': {}, 'season': {}}


def test_load_cache_corrupted_file_warns_and_continues(isolated_cwd, messages, capsys):
    cache_path = isolated_cwd / 'cache.json'
    cache_path.write_text('{not valid json')
    loaded = acg.load_cache(messages, str(cache_path))
    assert loaded == {'moon': {}, 'season': {}}
    captured = capsys.readouterr()
    assert captured.out  # a warning was printed, not a silent failure
