# spotify-sync

## English

`spotify-sync` keeps a local music directory aligned with Spotify playlists,
using [spotDL](https://github.com/spotDL/spotify-downloader) as its download
backend. The filesystem is the source of truth: deleting a local track makes it
eligible for download on the next update.

### Install and configure

Clone the repository and enter its directory:

```bash
git clone https://github.com/tu_usuario/spotify-sync.git
cd spotify-sync
```

Install it with `pipx` (recommended for command-line applications on Debian and
other Linux distributions):

```bash
pipx install .
```

Alternatively, install it in the active Python environment:

```bash
pip install .
```

For development, use an editable installation instead:

```bash
pipx install --editable .
# or: pip install -e .
```

Then run:

```bash
spotify-sync update
```

`pip install spotify-sync` will only work once a release has been published on
PyPI. Replace `tu_usuario` in the clone URL with the final GitHub account or
organization name.

The first run creates `config.json` and `playlists.txt` in the current
directory. Add one Spotify playlist URL per line to `playlists.txt`; blank
lines and lines beginning with `#` are ignored.

Edit `config.json` to change the library location and download behaviour:

```json
{
  "music_directory": "./Music",
  "download_format": "mp3",
  "threads": 4,
  "overwrite": false
}
```

| Setting | What it changes |
| --- | --- |
| `music_directory` | The one directory used for both downloading songs and scanning existing songs. It may be relative to `config.json` (for example `./Music`) or absolute (for example `/home/user/Music/Spotify`). |
| `download_format` | Output format: `mp3`, `flac`, `opus`, `m4a`, or `wav`. |
| `threads` | Number of spotDL download threads; it must be a positive integer. |
| `overwrite` | When `true`, permits spotDL to overwrite a matching output file. Usually leave it as `false`. |

To keep the configuration files somewhere other than the directory where you
run the command, pass that location explicitly:

```bash
spotify-sync update --project-dir /path/to/spotify-sync-config
```

This directory contains `config.json`, `playlists.txt`, and the temporary
`.spotify-sync` folder. The music files themselves are written to the location
configured by `music_directory`.

Useful commands are `spotify-sync update`, `spotify-sync doctor`,
`spotify-sync config`, `spotify-sync clean`, and `spotify-sync version`.

Track matching uses normalized artist/title metadata (ID3/Vorbis/etc.) and
falls back to filenames such as `Artist - Title.mp3` when metadata is absent.

## Español

`spotify-sync` mantiene una carpeta local de música sincronizada con playlists
de Spotify y usa [spotDL](https://github.com/spotDL/spotify-downloader) como
motor de descarga. El contenido de la carpeta es la fuente de verdad: si borras
una canción manualmente, se volverá a descargar en la siguiente actualización.

### Instalación y configuración

Clona el repositorio y entra en su carpeta:

```bash
git clone https://github.com/tu_usuario/spotify-sync.git
cd spotify-sync
```

Instálalo con `pipx` (recomendado para aplicaciones de línea de comandos en
Debian y otras distribuciones Linux):

```bash
pipx install .
```

Como alternativa, puedes instalarlo en el entorno Python activo:

```bash
pip install .
```

Para desarrollar el proyecto, usa una instalación editable:

```bash
pipx install --editable .
# o bien: pip install -e .
```

Después ejecútalo con:

```bash
spotify-sync update
```

`pip install spotify-sync` solo funcionará cuando publiques una versión en
PyPI. Sustituye `tu_usuario` en la URL de clonación por la cuenta u organización
final de GitHub.

La primera ejecución crea `config.json` y `playlists.txt` en el directorio
actual. Añade una URL de playlist por línea en `playlists.txt`; se ignoran las
líneas vacías y las que empiezan por `#`.

Para cambiar rutas, carpetas o el comportamiento de descarga, edita
`config.json`:

```json
{
  "music_directory": "./Music",
  "download_format": "mp3",
  "threads": 4,
  "overwrite": false
}
```

| Variable | Qué modifica |
| --- | --- |
| `music_directory` | Es la única carpeta usada tanto para descargar canciones como para escanear las ya existentes. Puede ser relativa a `config.json` (por ejemplo `./Music`) o absoluta (por ejemplo `/home/usuario/Música/Spotify`). |
| `download_format` | Formato de salida: `mp3`, `flac`, `opus`, `m4a` o `wav`. |
| `threads` | Número de hilos de descarga de spotDL; debe ser un entero positivo. |
| `overwrite` | Si es `true`, permite a spotDL sobrescribir un archivo de salida coincidente. Normalmente conviene dejarlo en `false`. |

Si quieres guardar `config.json` y `playlists.txt` en otra ubicación distinta
del directorio desde el que ejecutas el comando, indícala así:

```bash
spotify-sync update --project-dir /ruta/a/la-configuracion
```

En ese directorio estarán `config.json`, `playlists.txt` y la carpeta temporal
`.spotify-sync`. Las canciones se guardarán en la ruta indicada por
`music_directory`.

Los comandos disponibles son `spotify-sync update`, `spotify-sync doctor`,
`spotify-sync config`, `spotify-sync clean` y `spotify-sync version`.

La comparación de canciones usa primero los metadatos normalizados de
artista/título (ID3, Vorbis, etc.). Si no existen, usa como respaldo nombres
del estilo `Artista - Título.mp3`.
