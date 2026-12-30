"""FindYourSong's Streamlit interface. Credentials and ranking stay on the server."""

import os
from pathlib import Path
import random

import requests
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials
import streamlit as st
from streamlit.components.v1 import declare_component

from song_catalog import FEATURES, GENRES, PREFERENCES, load_catalog


VIEW = declare_component("findsong", path=str(Path(__file__).parent / "web"))
DEFAULT_ID = "1P5UsHGwu5h9Cg0DYGswMM"  # Somebody Else by The 1975
PAGE_SIZE = 6


@st.cache_resource(show_spinner=False)
def catalog_data():
    return load_catalog()


@st.cache_data(ttl=600, max_entries=100, show_spinner=False)
def search_spotify(query):
    client = spotipy.Spotify(
        auth_manager=SpotifyClientCredentials(
            client_id=os.environ["CLIENT_ID"], client_secret=os.environ["CLIENT_SECRET"],
        ),
        requests_timeout=15, retries=0,
    )
    return client.search(q=query, type="track", limit=10)["tracks"]["items"]


def song(row):
    return {
        "id": row["id"], "name": row["name"], "artist": row["artists_name"],
        "year": int(row["release_year"]), "duration": int(row["duration_ms"]),
        "features": {key: float(row[key]) for key in FEATURES},
    }


def songs(rows):
    return [song(row) for _, row in rows.iterrows()]


def spotify_songs(catalog, query):
    """Expose just the fields used for display and verified track selection."""
    entries = []
    for track in search_spotify(query):
        if not track or not track.get("id"):
            continue
        album = track.get("album") or {}
        images = album.get("images") or []
        match = catalog.match_spotify_track(track)
        entry = song(catalog.tracks.loc[match[0]]) if match else {}
        entry.update(
            id=track["id"], name=track["name"], artist=", ".join(a["name"] for a in track["artists"]),
            album=album.get("name"), year=(album.get("release_date") or "")[:4],
            duration=track.get("duration_ms"), image=images[0]["url"] if images else None,
            match=match[1] if match else None, preview=track.get("preview_url"),
        )
        entries.append((entry, match[0] if match else None))
    return entries


def genre_page(catalog, request):
    genre = request["genre"]
    start, end = int(request["start"]), int(request["end"])
    values = [float(request["values"][key]) for key in PREFERENCES]
    if genre not in GENRES or start > end:
        raise ValueError
    if not all(0 <= v <= (245 if key == "tempo" else 1) for key, v in zip(PREFERENCES, values)):
        raise ValueError
    ranked = catalog.by_genre(genre, start, end, values)
    page = max(0, min(int(request.get("page", 0)), (len(ranked) - 1) // PAGE_SIZE))
    offset = page * PAGE_SIZE
    return dict(total=len(ranked), offset=offset, tracks=songs(ranked.iloc[offset:offset+PAGE_SIZE]))


def respond(catalog, event, spotify_enabled):
    kind = event.get("kind", "song")
    if kind == "genre":
        return genre_page(catalog, event)

    query = str(event.get("query", "")).strip()[:150]
    if event.get("source") == "spotify":
        if not spotify_enabled or not query:
            return dict(error="Spotify search is unavailable. Try the catalog instead.")
        entries = spotify_songs(catalog, query)
        if kind == "search":
            return dict(results=[item for item, _ in entries])
        seed, index = next((item, i) for item, i in entries if item["id"] == event["id"])
    elif kind == "search":
        return dict(results=songs(catalog.search(query)))
    else:
        if kind == "shuffle":
            index = random.choice(catalog.tracks.index[catalog.tracks.id != event.get("id")])
        else:
            index = catalog.tracks.index[catalog.tracks.id == event.get("id", DEFAULT_ID)][0]
        seed = song(catalog.tracks.loc[index])
    return dict(seed=seed, tracks=songs(catalog.recommend(index)) if index is not None else [])


def response(catalog, event, spotify_enabled):
    try:
        return respond(catalog, event, spotify_enabled)
    except spotipy.SpotifyException as exc:
        message = {
            429: "Spotify’s search limit has been reached.",
            401: "Spotify denied this search request.",
            403: "Spotify denied this search request.",
        }.get(exc.http_status, "Spotify search is temporarily unavailable.")
        return dict(error=message + " Try the catalog instead.")
    except (requests.RequestException, spotipy.oauth2.SpotifyOauthError):
        return dict(error="Couldn’t reach Spotify. Try the catalog instead.")
    except (ValueError, KeyError, TypeError, IndexError, StopIteration, OverflowError):
        return dict(error="That selection is unavailable. Please try another.")


def show(initial_mode):
    st.set_page_config(page_title="FindYourSong", page_icon="💿", layout="wide",
                       initial_sidebar_state="collapsed")
    st.markdown("""
        <style>
        .stApp header, .stApp footer, .stApp [data-testid="stSidebar"],
        .stApp [data-testid="collapsedControl"] {display:none!important}
        .main .block-container {padding:0;max-width:none}
        .main [data-testid="stVerticalBlock"] {gap:0}
        .main iframe {display:block;width:100%;height:100vh;height:100dvh;border:0}
        </style>""", unsafe_allow_html=True)

    catalog = catalog_data()
    spotify_enabled = bool(os.environ.get("CLIENT_ID") and os.environ.get("CLIENT_SECRET"))
    event = st.session_state.get("finder") or {}
    if not isinstance(event, dict):
        event = {}
    years = catalog.tracks.release_year
    VIEW(
        key="finder", initial=initial_mode, spotify=spotify_enabled,
        count=len(catalog.tracks), genres=GENRES, first=int(years.min()), last=int(years.max()),
        kind=event.get("kind", "song"), seq=event.get("seq", 0),
        result=response(catalog, event, spotify_enabled),
    )
