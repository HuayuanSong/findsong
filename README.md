# FindYourSong 🎶

A Streamlit app that recommends songs using audio-feature similarity. Search for
a song, or explore tracks by genre, release year and adjustable audio preferences.

**[Try the app on Hugging Face Spaces](https://huggingface.co/spaces/huathedev/spotify-song-recommender-working)**

**14-second demo** · See why FindYourSong ranks “Electric Touch” by A R I Z O N A
as the closest match to “Somebody Else” by The 1975. Both tracks clock in at
101 BPM, the tempo of the original instrumental created for this demo.

https://github.com/user-attachments/assets/97a6abb2-3f03-4eea-a4a9-93602f387b38

## How it works

| Page | Input | Recommendation method |
| --- | --- | --- |
| **Recommend from Song** | A song selected from Spotify search or the bundled catalog | Euclidean nearest neighbours across eight standardized audio features; excludes the selected song and other releases of the same artist/title. |
| **Recommend from Genre Features** | Genre, year range and six audio-feature sliders | Filters the catalog, keeps up to 500 tracks by popularity, then ranks them with scikit-learn's `NearestNeighbors` using the original six feature values. |

Both paths use the bundled **10,675-track historical dataset**, derived from the
[Spotify and Genius Track Dataset](https://www.kaggle.com/datasets/saurabhshahane/spotgen-music-dataset).
The app presents feature charts and Spotify links; the genre page also embeds
Spotify players. These are audio-similarity recommendations, not personalized
recommendations based on listening history.

## Architecture

GitHub stores the source code and data. Hugging Face builds the Docker image and
runs the Streamlit interface and Python recommendation code together on CPU.
Spotify credentials remain on the server as private Space Secrets.

```mermaid
flowchart TD
    github["GitHub: HuayuanSong/findsong<br/>Source code, dataset and Dockerfile"]
    browser["User's browser<br/>Song search or genre/audio preferences"]
    spotify["Spotify Web API<br/>Search, track metadata and artwork URLs"]
    players["Spotify<br/>Track links and embedded players"]

    subgraph hf["Hugging Face Space · Docker · CPU"]
        container["Docker image<br/>Python 3.10 + Streamlit"]
        app["Streamlit server<br/>Input controls and page routing"]
        secrets["Private Space Secrets<br/>CLIENT_ID and CLIENT_SECRET"]
        catalog["Bundled CSV<br/>Track metadata and stored audio features"]
        match["Song selection<br/>Match Spotify result or search catalog"]
        songknn["Song similarity<br/>8 standardized features + Euclidean neighbours"]
        filter["Genre and year filter<br/>Up to 500 tracks by popularity"]
        genreknn["Genre recommendations<br/>scikit-learn NearestNeighbors · 6 features"]
        output["Results<br/>Songs, charts and Spotify links<br/>Coverage message when features are unavailable"]

        container --> app
        secrets -. "Server-side authentication" .-> app
        app -->|Selected song| match
        catalog --> match
        match -->|Verified feature match| songknn
        catalog --> songknn
        match -->|No feature match| output
        songknn --> output
        app -->|Genre, years and sliders| filter
        catalog --> filter
        filter --> genreknn
        genreknn --> output
    end

    github -->|Deploy repository files| container
    browser -->|Inputs| app
    app -->|Optional search| spotify
    spotify -->|Search results| match
    output -->|Rendered interface| browser
    browser -->|Listen or open a track| players
```

The song page uses Spotify for discovery and artwork, **not** its restricted
Audio Features or Recommendations endpoints. A search result matches stored
features by track ID, or by the same artist/title and a duration within two
seconds; alternate-release matches are labelled. Songs outside the catalog show
a coverage message. Searching the bundled catalog and using the genre page need
no API credentials.

## Run locally

```sh
docker build -t findsong .
docker run --rm -p 7860:7860 findsong
```

Open **http://localhost:7860**. To enable Spotify search, set `CLIENT_ID` and
`CLIENT_SECRET` in your shell and pass them into the container:

```sh
docker run --rm -p 7860:7860 -e CLIENT_ID -e CLIENT_SECRET findsong
```

On Hugging Face, add those names under **Settings → Variables and secrets → New
secret**, rather than as public Variables. The Docker Space uses port `7860`;
its README metadata must specify `sdk: docker` and `app_port: 7860`.

## Validation

With Python 3.10, install the app dependencies and pytest, then run:

```sh
python -m pip install -r requirements.txt pytest
python -m pytest -q
```

Tests cover catalog search, exact and alternate-release matching, rejection of
different artists and song versions, invalid feature rows, seed exclusion, and
ranking that is independent of tempo units. Spotify access is not required for
these tests.
