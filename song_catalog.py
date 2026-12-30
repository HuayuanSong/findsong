"""Song matching and audio-feature neighbours in the bundled historical catalog."""

from ast import literal_eval
from pathlib import Path
import re
import unicodedata

import numpy as np
import pandas as pd


FEATURES = (
    "acousticness", "danceability", "energy", "instrumentalness",
    "liveness", "speechiness", "valence", "tempo",
)
DATA_PATH = Path(__file__).parent / "data" / "clean_data.csv"
GENRES = ("Dance Pop", "Electronic", "Electropop", "Hip Hop", "Jazz",
          "K-pop", "Latin", "Pop", "Pop Rap", "R&B", "Rock")
PREFERENCES = ("acousticness", "danceability", "energy", "instrumentalness", "valence", "tempo")


def normalized(text):
    text = unicodedata.normalize("NFKC", str(text)).casefold()
    return " ".join(re.findall(r"\w+", text))


class SongCatalog:
    def __init__(self, tracks):
        tracks = tracks.copy()
        for column in (*FEATURES, "duration_ms", "popularity"):
            tracks[column] = pd.to_numeric(tracks[column], errors="coerce")
        valid = np.isfinite(tracks[list(FEATURES)]).all(axis=1)
        self.tracks = tracks.loc[valid].drop_duplicates("id").reset_index(drop=True)
        self.names = self.tracks["name"].map(normalized)
        self.artists = self.tracks["artists_name"].map(normalized)
        self.search_text = self.names + " " + self.artists
        values = self.tracks[list(FEATURES)].to_numpy(dtype=float)
        # Standardize each feature so BPM cannot dominate values in [0, 1].
        scale = values.std(axis=0)
        scale[scale == 0] = 1
        self.vectors = (values - values.mean(axis=0)) / scale

    def search(self, query, limit=30):
        words = normalized(query).split()
        if not words:
            return self.tracks.iloc[:0]
        mask = pd.Series(True, index=self.tracks.index)
        for word in words:
            mask &= self.search_text.str.contains(word, regex=False)
        return self.tracks.loc[mask].sort_values(
            "popularity", ascending=False, kind="stable"
        ).head(limit)

    def match_spotify_track(self, track):
        """Match an ID, or a same-artist/title edition with near-identical duration.

        A title alone must never match a cover or a different artist's song.
        The returned method is displayed so edition matches are not hidden.
        """
        exact = self.tracks.index[self.tracks["id"] == track.get("id")]
        if len(exact):
            return int(exact[0]), "id"
        artists = track.get("artists") or []
        if not artists or not track.get("duration_ms") or not track.get("name"):
            return None
        primary = artists[0]
        same_artist = (
            (self.tracks["artists_id"] == primary.get("id"))
            | (self.artists == normalized(primary.get("name", "")))
        )
        durations = abs(self.tracks["duration_ms"] - track["duration_ms"])
        candidates = self.tracks.index[
            (self.names == normalized(track["name"])) & same_artist & (durations <= 2000)
        ]
        if len(candidates):
            return int(durations.loc[candidates].idxmin()), "edition"
        return None

    def recommend(self, seed_index, limit=10):
        # Exclude the seed and alternate editions of the same artist/title.
        same_song = (
            (self.names == self.names.loc[seed_index])
            & (self.artists == self.artists.loc[seed_index])
        ).to_numpy()
        distances = np.square(self.vectors - self.vectors[seed_index]).sum(axis=1)
        candidates = np.flatnonzero(~same_song)
        nearest = candidates[np.argsort(distances[candidates], kind="stable")[:limit]]
        return self.tracks.iloc[nearest].copy()

    def by_genre(self, genre, start, end, values):
        """Use the genre page's original raw six-feature distance and popularity cap."""
        from sklearn.neighbors import NearestNeighbors

        years = self.tracks["release_year"].between(start, end)
        tag = genre.lower()
        candidates = self.tracks[years & self.tracks["genres"].map(lambda tags: tag in tags)]
        candidates = candidates.sort_values("popularity", ascending=False).head(500)
        if candidates.empty:
            return candidates
        # Set the count at query time so scikit-learn keeps the original tie order.
        neighbors = NearestNeighbors()
        neighbors.fit(candidates[list(PREFERENCES)].to_numpy())
        indices = neighbors.kneighbors([values], n_neighbors=len(candidates), return_distance=False)[0]
        return candidates.iloc[indices]


def load_catalog(path=DATA_PATH):
    # The file contains lyrics; only load the metadata and features we need.
    columns = [
        "id", "name", "artists_id", "artists_name", "duration_ms",
        "popularity", "release_year", "genres", *FEATURES,
    ]
    return SongCatalog(pd.read_csv(path, usecols=columns, converters={"genres": literal_eval}))
