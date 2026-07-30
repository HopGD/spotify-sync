"""Write ID3/Vorbis tags + cover art with :mod:`mutagen`.

The writer is format-aware and only touches the tags it understands.
Unsupported formats raise :class:`MetadataError``.

The ``mutagen`` import is deferred so importing the package does not require
``mutagen`` to be installed.
"""

from __future__ import annotations

import contextlib
import mimetypes
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from ..core.exceptions import MetadataError
from ..core.models import SUPPORTED_FORMATS, Song

__all__ = ["TagWriter"]

_PICTURE_MIMETYPES: Final = (
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
)

if TYPE_CHECKING:
    from mutagen import File as mutagen_file  # noqa: F401
    from mutagen.flac import FLAC, Picture  # noqa: F401
    from mutagen.id3 import APIC, ID3, TALB, TDRC, TIT2, TPE1, TRCK, TPOS  # noqa: F401
    from mutagen.mp4 import MP4  # noqa: F401


def _import_mutagen() -> tuple[Any, ...]:
    try:
        from mutagen import File as mutagen_file
        from mutagen.flac import FLAC, Picture
        from mutagen.id3 import APIC, ID3, TALB, TDRC, TIT2, TPE1, TRCK, TPOS
        from mutagen.mp4 import MP4
    except ImportError as error:
        raise MetadataError(
            "mutagen is required to write tags. Install it with `pip install mutagen`."
        ) from error
    return mutagen_file, FLAC, Picture, APIC, ID3, TALB, TDRC, TIT2, TPE1, TRCK, TPOS, MP4


class TagWriter:
    """Embed metadata and (optionally) cover art into an audio file."""

    def write(
        self,
        audio_path: Path,
        song: Song,
        *,
        cover: bytes | None = None,
    ) -> None:
        """Write artist/title/album/track/disc/date plus optional cover."""
        suffix = audio_path.suffix.lstrip(".").lower()
        if suffix not in SUPPORTED_FORMATS:
            raise MetadataError(f"Unsupported audio format: {suffix}")
        (
            mutagen_file,
            FLAC,
            Picture,
            APIC,
            ID3,
            TALB,
            TDRC,
            TIT2,
            TPE1,
            TRCK,
            TPOS,
            MP4,
        ) = _import_mutagen()
        try:
            if suffix == "mp3":
                self._write_id3(
                    audio_path,
                    song,
                    cover,
                    ID3=ID3,
                    APIC=APIC,
                    TALB=TALB,
                    TDRC=TDRC,
                    TIT2=TIT2,
                    TPE1=TPE1,
                    TRCK=TRCK,
                    TPOS=TPOS,
                )
            elif suffix == "flac":
                self._write_flac(audio_path, song, cover, FLAC=FLAC, Picture=Picture)
            elif suffix in {"m4a", "mp4"}:
                self._write_m4a(audio_path, song, cover, MP4=MP4)
            elif suffix == "opus":
                self._write_opus(audio_path, song, cover, mutagen_file=mutagen_file, APIC=APIC)
            else:  # "wav" — Vorbis comments are also accepted by mutagen
                self._write_vorbis(audio_path, song, cover, mutagen_file=mutagen_file, Picture=Picture)
        except MetadataError:
            raise
        except Exception as error:
            raise MetadataError(f"Could not tag {audio_path}: {error}") from error

    # Per-format helpers ----------------------------------------------------

    @staticmethod
    def _write_id3(
        audio_path: Path,
        song: Song,
        cover: bytes | None,
        *,
        ID3: Any,
        APIC: Any,
        TALB: Any,
        TDRC: Any,
        TIT2: Any,
        TPE1: Any,
        TRCK: Any,
        TPOS: Any,
    ) -> None:
        try:
            tags = ID3(audio_path)
        except Exception:
            tags = ID3()
        tags.delall("TPE1")
        tags.delall("TIT2")
        tags.delall("TALB")
        tags.delall("TRCK")
        tags.delall("TPOS")
        tags.delall("TDRC")
        tags.delall("APIC:")
        tags.add(TPE1(encoding=3, text=[song.artist]))
        tags.add(TIT2(encoding=3, text=[song.title]))
        if song.album:
            tags.add(TALB(encoding=3, text=[song.album]))
        if song.track_number:
            tags.add(TRCK(encoding=3, text=[str(song.track_number)]))
        if song.disc_number:
            tags.add(TPOS(encoding=3, text=[str(song.disc_number)]))
        if song.release_date:
            tags.add(TDRC(encoding=3, text=[song.release_date[:4]]))
        if cover:
            tags.add(
                APIC(
                    encoding=3,
                    mime=_guess_mime(cover),
                    type=3,
                    desc="cover",
                    data=cover,
                )
            )
        tags.save(audio_path)

    @staticmethod
    def _write_flac(
        audio_path: Path,
        song: Song,
        cover: bytes | None,
        *,
        FLAC: Any,
        Picture: Any,
    ) -> None:
        audio = FLAC(audio_path)
        audio["artist"] = song.artist
        audio["title"] = song.title
        if song.album:
            audio["album"] = song.album
        if song.track_number:
            audio["tracknumber"] = str(song.track_number)
        if song.disc_number:
            audio["discnumber"] = str(song.disc_number)
        if song.release_date:
            audio["date"] = song.release_date[:4]
        if cover:
            picture = Picture()
            picture.data = cover
            picture.mime = _guess_mime(cover)
            picture.type = 3
            audio.add_picture(picture)
        audio.save()

    @staticmethod
    def _write_m4a(audio_path: Path, song: Song, cover: bytes | None, *, MP4: Any) -> None:
        audio = MP4(audio_path)
        audio["\xa9nam"] = [song.title]
        audio["\xa9ART"] = [song.artist]
        if song.album:
            audio["\xa9alb"] = [song.album]
        if song.track_number:
            audio["trkn"] = [(song.track_number, 0)]
        if song.disc_number:
            audio["disk"] = [(song.disc_number, 0)]
        if song.release_date:
            audio["\xa9day"] = [song.release_date[:4]]
        if cover:
            audio["covr"] = [MP4.Cover(cover)]
        audio.save()

    @staticmethod
    def _write_opus(
        audio_path: Path,
        song: Song,
        cover: bytes | None,
        *,
        mutagen_file: Any,
        APIC: Any,
    ) -> None:
        audio = mutagen_file(audio_path, easy=True)
        if audio is None:
            raise MetadataError(f"mutagen could not open {audio_path}")
        if audio.tags is None:
            audio.add_tags()
        tags = audio.tags
        tags["artist"] = song.artist
        tags["title"] = song.title
        if song.album:
            tags["album"] = song.album
        if song.track_number:
            tags["tracknumber"] = str(song.track_number)
        if song.disc_number:
            tags["discnumber"] = str(song.disc_number)
        if song.release_date:
            tags["date"] = song.release_date[:4]
        if cover:
            with contextlib.suppress(Exception):
                tags.add(APIC(encoding=3, mime=_guess_mime(cover), type=3, desc="cover", data=cover))
        audio.save()

    @staticmethod
    def _write_vorbis(
        audio_path: Path,
        song: Song,
        cover: bytes | None,
        *,
        mutagen_file: Any,
        Picture: Any,
    ) -> None:
        audio = mutagen_file(audio_path, easy=True)
        if audio is None:
            raise MetadataError(f"mutagen could not open {audio_path}")
        if audio.tags is None:
            audio.add_tags()
        tags = audio.tags
        tags["artist"] = song.artist
        tags["title"] = song.title
        if song.album:
            tags["album"] = song.album
        if song.track_number:
            tags["tracknumber"] = str(song.track_number)
        if song.disc_number:
            tags["discnumber"] = str(song.disc_number)
        if song.release_date:
            tags["date"] = song.release_date[:4]
        if cover:
            picture = Picture()
            picture.data = cover
            picture.mime = _guess_mime(cover)
            picture.type = 3
            tags.add(picture)
        audio.save()


def _guess_mime(data: bytes) -> str:
    if data.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG"):
        return "image/png"
    if data.startswith(b"GIF"):
        return "image/gif"
    if data.startswith(b"RIFF") and b"WEBP" in data[:16]:
        return "image/webp"
    guess, _ = mimetypes.guess_type("cover.bin")
    return guess or "image/jpeg"
