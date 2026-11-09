import os

import plotly.express as px
import requests
import spotipy
import streamlit as st
from spotipy.oauth2 import SpotifyClientCredentials

from song_catalog import FEATURES, load_catalog


st.set_page_config(
    page_title="Find Songs Similar to Yours🎤", page_icon="🎤", layout="wide"
)
st.title("Analyze Song and Get Recommendations🎤")
st.write("Choose a song to find tracks with similar audio characteristics.")
st.caption(
    "Spotify supplies search results and artwork. Audio features and similarity "
    "recommendations come from the bundled historical dataset, not Spotify's "
    "restricted recommendation service. Newer songs may not be covered."
)


@st.cache_resource
def get_catalog():
    return load_catalog()


@st.cache_data(ttl=600, show_spinner=False)
def search_spotify(query):
    client = spotipy.Spotify(
        auth_manager=SpotifyClientCredentials(
            client_id=os.environ["CLIENT_ID"],
            client_secret=os.environ["CLIENT_SECRET"],
        ),
        requests_timeout=15,
        retries=0,
    )
    return client.search(q=query, type="track", limit=10)["tracks"]["items"]


catalog = get_catalog()
has_credentials = bool(os.environ.get("CLIENT_ID") and os.environ.get("CLIENT_SECRET"))
sources = ["Spotify", "Bundled song catalog"] if has_credentials else ["Bundled song catalog"]
source = st.radio("Search in", sources, horizontal=True)
query = st.text_input("Enter a song title or artist", value="Somebody Else").strip()
if not query:
    st.info("Enter a song title or artist to search.")
    st.stop()

spotify_track = None
match_method = "id"
if source == "Spotify":
    try:
        with st.spinner("Searching Spotify…"):
            tracks = search_spotify(query)
    except spotipy.SpotifyException as error:
        if error.http_status == 429:
            message = "Spotify's request limit has been reached. Try again later."
        elif error.http_status in (401, 403):
            message = "Spotify has denied this search request."
        else:
            message = "Spotify search is temporarily unavailable."
        st.warning(message + " You can search the bundled song catalog instead.")
        st.stop()
    except (requests.RequestException, spotipy.oauth2.SpotifyOauthError):
        st.warning(
            "Unable to connect to Spotify. You can search the bundled song catalog instead."
        )
        st.stop()
    if not tracks:
        st.info("Spotify found no matching songs. Try another title or artist, or the bundled song catalog.")
        st.stop()
    matches = [catalog.match_spotify_track(track) for track in tracks]
    first_covered = next((i for i, match in enumerate(matches) if match is not None), 0)

    def result_label(index):
        track = tracks[index]
        artists = ", ".join(artist["name"] for artist in track["artists"])
        album = track.get("album", {}).get("name", "")
        coverage = "audio features available" if matches[index] else "not in bundled catalog"
        return f'{track["name"]} — {artists} · {album} · {coverage}'

    choice = st.selectbox(
        "Choose a song", range(len(tracks)), index=first_covered,
        format_func=result_label, key="spotify_choice_" + query,
    )
    spotify_track = tracks[choice]
    match = matches[choice]
    seed_index, match_method = match if match is not None else (None, None)
    title = spotify_track["name"]
    artist = ", ".join(item["name"] for item in spotify_track["artists"])
    track_id = spotify_track["id"]
else:
    candidates = catalog.search(query)
    if candidates.empty:
        st.info(
            "No matching song in the bundled historical catalog. Try another title or artist."
        )
        st.stop()
    seed_index = st.selectbox(
        "Choose a song", candidates.index.tolist(),
        format_func=lambda index: (
            f'{catalog.tracks.loc[index, "name"]} — '
            f'{catalog.tracks.loc[index, "artists_name"]}'
        ),
        key="catalog_choice_" + query,
    )
    seed = catalog.tracks.loc[seed_index]
    title, artist, track_id = seed["name"], seed["artists_name"], seed["id"]

details, recommendations = st.columns(2)
with details:
    st.subheader(f"{title} — {artist}")
    st.markdown(f"[Open this song on Spotify](https://open.spotify.com/track/{track_id})")
    if spotify_track:
        images = spotify_track.get("album", {}).get("images") or []
        if images:
            st.image(images[0]["url"], use_column_width=True)
        preview = spotify_track.get("preview_url")
        if preview:
            st.audio(preview, format="audio/mpeg")
    if seed_index is not None:
        seed = catalog.tracks.loc[seed_index]
        if match_method == "edition":
            st.caption(
                "Stored features are from another release with the same title and artist "
                "and a matching duration; they were not fetched live from Spotify."
            )
        chart_data = seed[list(FEATURES[:-1])].astype(float).rename_axis("Feature").reset_index(name="Value")
        fig = px.bar(chart_data, x="Value", y="Feature", orientation="h", range_x=[0, 1])
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(fig, use_container_width=True)
        st.metric("BPM (stored audio features)", f'{seed["tempo"]:.1f}')

with recommendations:
    st.subheader("You might also like")
    if seed_index is None:
        st.info(
            "This song is not covered by the bundled audio-feature dataset. Spotify "
            "does not provide these features to this app, so we cannot calculate "
            "similarity for it. Choose a result marked 'audio features available', "
            "search the bundled song catalog, or use Recommend from Genre Features."
        )
    else:
        st.caption(
            f"Nearest neighbours among {len(catalog.tracks):,} catalog tracks, using "
            "eight standardized audio features. These are audio-similarity matches, "
            "not personalized recommendations."
        )
        for _, track in catalog.recommend(seed_index).iterrows():
            st.write(f'**{track["name"]}** — {track["artists_name"]}')
            st.markdown(f'[Listen on Spotify](https://open.spotify.com/track/{track["id"]})')
