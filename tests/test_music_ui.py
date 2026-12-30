"""Offline checks for FindYourSong's two entry points."""

import pytest
import spotipy

import music_ui
from song_catalog import PREFERENCES, load_catalog


@pytest.fixture(scope="module")
def catalog():
    return load_catalog()


def genre_request(**changes):
    return dict(
        kind="genre", genre="Rock", start=1980, end=2019,
        values=dict(zip(PREFERENCES, [.5, .5, .5, .5, .45, 125.01])),
    ) | changes


def test_results_keep_catalog_order_and_expose_only_needed_data(catalog):
    result = music_ui.respond(catalog, {}, False)
    seed = catalog.tracks.index[catalog.tracks.id == music_ui.DEFAULT_ID][0]
    assert [t["id"] for t in result["tracks"]] == catalog.recommend(seed).id.tolist()
    assert set(result["seed"]) == {"name", "artist", "id", "features", "duration", "year"}


def test_genre_pages(catalog):
    first = music_ui.genre_page(catalog, genre_request())
    last = music_ui.genre_page(catalog, genre_request(page=1000))
    assert first["total"] == 500
    assert len(first["tracks"]) == 6
    assert first["tracks"][0]["name"] == "Easy"
    assert last["offset"] == 498
    assert len(last["tracks"]) == 2


def test_empty_genre_range_does_not_fit_empty_data(catalog):
    result = music_ui.genre_page(catalog, genre_request(genre="K-pop", start=1951, end=1951))
    assert result == {"total": 0, "offset": 0, "tracks": []}


def test_alternate_edition_and_unsupported_release(catalog, monkeypatch):
    track = dict(name="Somebody Else", artists=[{"name": "The 1975"}], duration_ms=347526)
    monkeypatch.setattr(music_ui, "search_spotify", lambda _: [
        dict(track, id="alternate"), dict(track, id="live", name="Somebody Else - Live"),
    ])
    event = dict(kind="song", source="spotify", query="Somebody Else")
    alternate = music_ui.respond(catalog, dict(event, id="alternate"), True)
    unsupported = music_ui.respond(catalog, dict(event, id="live"), True)
    assert alternate["seed"]["match"] == "edition"
    assert len(alternate["tracks"]) == 10
    assert "features" not in unsupported["seed"]
    assert unsupported["tracks"] == []


def test_search_limit_and_no_credentials(catalog, monkeypatch):
    def limited(_):
        raise spotipy.SpotifyException(429, -1, "quota")

    monkeypatch.setattr(music_ui, "search_spotify", limited)
    request = dict(kind="search", query="Radiohead", source="spotify")
    assert "limit" in music_ui.response(catalog, request, True)["error"]
    assert "unavailable" in music_ui.response(catalog, request, False)["error"]
    result = music_ui.response(catalog, dict(request, source="catalog"), False)
    assert result["results"][0]["artist"] == "Radiohead"
