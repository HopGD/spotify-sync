# spotify-sync v2

> Modular CLI to keep a local music folder in sync with **Spotify, CSV, JSON**,
> using **yt-dlp** (Python API) + an explicit **scoring engine** so the first
> YouTube hit is never blindly downloaded.

`spotify-sync` keeps a local music folder in sync with one or more **song
sources** (Spotify playlists, CSV files, JSON files, …). You only need to add
or remove songs from your source; the tool figures out where to download the
audio from, picks the best candidate, embeds metadata and cover art and is done.

The architecture is intentionally split into four independent engines so that
each one can be swapped, tested or extended without touching the rest:

```
MusicSource  →  SearchEngine  →  RankingEngine  →  DownloadEngine
   (Spotify,       (YouTube,        (VideoScorer,     (yt-dlp today,
    CSV, JSON…)     etc.)            rules)            anything tomorrow)
```

- `MusicSource` only returns `Song` objects; nothing else in the program knows
  where they came from.
- `SearchEngine` receives a `Song` and returns a list of `VideoCandidate`s.
- `RankingEngine` scores those candidates and chooses the best one.
- `DownloadEngine` only knows how to download a chosen `VideoCandidate`.

### Why a rewrite

v1 was slow because it delegated everything to a single `spotdl` process.
v2 instead:

- calls `yt-dlp`'s **Python API** directly (no spawned subprocess per song),
- runs the queue with a `ThreadPoolExecutor`,
- scores candidates with explicit rules so the first YouTube hit is **not**
  blindly downloaded.

The filesystem is still the source of truth: deleting a local track makes it
eligible for re-download on the next run.

### Install

```bash
git clone https://github.com/tu_usuario/spotify-sync.git
cd spotify-sync
pipx install .
# or: pip install .
# development:
pipx install --editable .
```

### Configure

The first run creates a `config.json` and a `playlists.txt` next to the
working directory (override the location with `--project-dir`).

`config.json`:

```json
{
  "music_directory": "./Music",
  "download_format": "mp3",
  "workers": 8,
  "max_search_results": 10,
  "minimum_score": 70,
  "overwrite": false,
  "spotify": {
    "client_id": "",
    "client_secret": ""
  }
}
```

| Setting | Effect |
| --- | --- |
| `music_directory` | Folder where songs are stored and scanned. Relative paths are resolved against the config file. |
| `download_format` | `mp3`, `flac`, `opus`, `m4a`, `wav`. |
| `workers` | Number of parallel downloads (`yt-dlp` workers). |
| `max_search_results` | Candidates per song, fed into the ranker. |
| `minimum_score` | Drop candidates below this score. |
| `overwrite` | Re-download even if the song already exists locally. |
| `spotify.client_id` / `client_secret` | Credentials for the Spotify Web API (Client Credentials flow, public playlists only). |

`playlists.txt` is one Spotify playlist URL per line. Lines beginning with
`#` are ignored.

### Usage

```bash
spotify-sync update              # sync everything that is missing
spotify-sync doctor              # check Python, yt-dlp, ffmpeg, internet, Spotify…
spotify-sync clean               # remove temporary files (.spotify-sync)
spotify-sync search "Muse Hysteria"   # see candidates and scores for a single song
spotify-sync config              # show validated configuration
spotify-sync stats               # summary of the local library
spotify-sync version             # show the installed version
```

### Tests

```bash
pipx install pytest
pytest
```

Tests cover normalisation, ranking, comparison, library scanning and the
pipeline glue.

---

## Español

> CLI modular para mantener una carpeta local de música sincronizada con
> **Spotify, CSV, JSON**, usando la **API de Python de yt-dlp** y un
> **puntuador** explícito para no descargar a ciegas el primer resultado de
> YouTube.

`spotify-sync` mantiene una carpeta local de música sincronizada con una o
varias **fuentes de canciones** (playlists de Spotify, CSV, JSON…). Tú solo
añades o quitas canciones de tus fuentes; la herramienta se encarga de buscar
el audio, puntuar candidatos, escribir metadatos y portada.

La arquitectura se divide en cuatro motores independientes para que cada uno
pueda sustituirse, probarse o ampliarse sin tocar el resto:

```
FuenteDeCanciones → Buscador → Puntuador → Descargador
   (Spotify,        (YouTube,    (Reglas,     (yt-dlp hoy,
    CSV, JSON…)      etc.)        Scoring)     cualquier cosa mañana)
```

### Por qué una reescritura

v1 era lenta porque delegaba todo en un único proceso de `spotdl`.
v2, en cambio:

- llama a la **API de Python** de `yt-dlp` directamente (no se lanza un
  subproceso por canción),
- ejecuta la cola con un `ThreadPoolExecutor`,
- puntúa los candidatos con reglas explícitas para no descargar
  ciegamente el primer resultado de YouTube.

El sistema de archivos sigue siendo la fuente de verdad: si borras una canción
local, vuelve a descargarse en la siguiente ejecución.

### Instalación

```bash
git clone https://github.com/tu_usuario/spotify-sync.git
cd spotify-sync
pipx install .
# o bien: pip install .
# desarrollo:
pipx install --editable .
```

### Configuración

La primera ejecución crea `config.json` y `playlists.txt` en el directorio
actual (puedes cambiarlo con `--project-dir`).

`config.json`:

```json
{
  "music_directory": "./Music",
  "download_format": "mp3",
  "workers": 8,
  "max_search_results": 10,
  "minimum_score": 70,
  "overwrite": false,
  "spotify": {
    "client_id": "",
    "client_secret": ""
  }
}
```

| Variable | Efecto |
| --- | --- |
| `music_directory` | Carpeta donde se guardan y escanean las canciones. Las rutas relativas se resuelven contra el archivo de configuración. |
| `download_format` | `mp3`, `flac`, `opus`, `m4a`, `wav`. |
| `workers` | Número de descargas en paralelo (workers de `yt-dlp`). |
| `max_search_results` | Candidatos por canción antes de puntuar. |
| `minimum_score` | Descarta candidatos con puntuación inferior. |
| `overwrite` | Re-descargar aunque la canción exista ya en local. |
| `spotify.client_id` / `client_secret` | Credenciales para la Web API de Spotify (Client Credentials, solo listas públicas). |

`playlists.txt` contiene una URL de playlist de Spotify por línea. Las líneas
que empiezan por `#` se ignoran.

### Uso

```bash
spotify-sync update              # sincroniza lo que falte
spotify-sync doctor              # comprueba Python, yt-dlp, ffmpeg, internet, Spotify…
spotify-sync clean               # borra temporales (.spotify-sync)
spotify-sync search "Muse Hysteria"   # muestra candidatos y puntuaciones
spotify-sync config              # muestra la configuración validada
spotify-sync stats               # resumen de la biblioteca local
spotify-sync version             # versión instalada
```

### Tests

```bash
pipx install pytest
pytest
```

Los tests cubren normalización, ranking, comparación, escaneo de biblioteca y
la orquestación del pipeline.
