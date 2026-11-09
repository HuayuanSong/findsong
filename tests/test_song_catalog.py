import numpy as np
import pandas as pd
import pytest

from song_catalog import FEATURES, SongCatalog, load_catalog


@pytest.fixture(scope="module")
def catalog():
    return load_catalog()


def test_catalog_search_finds_artist_and_title_without_loading_lyrics(catalog):
    results = catalog.search("Somebody Else The 1975")
    assert results["id"].tolist() == ["1P5UsHGwu5h9Cg0DYGswMM"]
    assert "lyrics" not in catalog.tracks
    assert catalog.search("").empty
    assert catalog.search("zzzz_no_matching_song").empty


def spotify_track(**changes):
    track = {
        "id": "another-release", "name": "Somebody Else", "duration_ms": 347526,
        "artists": [{"id": "3mIj9lX2MWuHmhNCA7LSCW", "name": "The 1975"}],
    }
    track.update(changes)
    return track


def test_exact_id_and_alternate_edition_are_distinguished(catalog):
    exact = catalog.match_spotify_track(spotify_track(id="1P5UsHGwu5h9Cg0DYGswMM"))
    edition = catalog.match_spotify_track(spotify_track())
    assert exact == (edition[0], "id")
    assert edition[1] == "edition"


@pytest.mark.parametrize("changes", [
    {"artists": [{"id": "ora", "name": "ORA"}]},
    {"name": "Somebody Else - Live"},
    {"duration_ms": 200000},
    {"duration_ms": None},
    {"artists": []},
])
def test_matching_never_substitutes_an_unverified_song(catalog, changes):
    assert catalog.match_spotify_track(spotify_track(**changes)) is None


def test_recommendations_are_unique_and_exclude_seed(catalog):
    seed_index = catalog.search("Somebody Else The 1975").index[0]
    results = catalog.recommend(seed_index)
    assert len(results) == 10
    assert results["id"].is_unique
    assert "1P5UsHGwu5h9Cg0DYGswMM" not in results["id"].tolist()
    assert np.isfinite(results[list(FEATURES)]).all().all()


def test_ranking_is_independent_of_tempo_units_and_excludes_other_editions(catalog):
    tracks = catalog.tracks.iloc[:50].copy()
    other_edition = tracks.iloc[[0]].copy()
    other_edition["id"] = "another-edition-of-seed"
    tracks = pd.concat([tracks, other_edition], ignore_index=True)
    original = SongCatalog(tracks)
    tracks["tempo"] *= 60
    scaled = SongCatalog(tracks)
    assert original.recommend(0)["id"].tolist() == scaled.recommend(0)["id"].tolist()
    assert "another-edition-of-seed" not in original.recommend(0, limit=100)["id"].tolist()


def test_invalid_feature_rows_are_not_recommended(catalog):
    tracks = catalog.tracks.iloc[:5].copy()
    tracks.loc[0, "energy"] = float("nan")
    tracks.loc[1, "tempo"] = float("inf")
    filtered = SongCatalog(tracks)
    assert len(filtered.tracks) == 3
    assert np.isfinite(filtered.vectors).all()
