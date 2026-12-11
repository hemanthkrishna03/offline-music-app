"""
MY MUSIC - Automatic Metadata Updater

What this script does:
1. Reads MP3 files from the project's songs/ folder.
2. Extracts ID3 metadata and embedded album art.
3. Adds only songs that are not already present in metadata.json.
4. Preserves every existing metadata entry.
5. Saves a backup of metadata.json before updating it.

Expected folder structure:

offline-music-app/
    main.py
    metadata.json
    songs/
        Song1.mp3
        Song2.mp3
    covers/
        default.jpg
"""

from __future__ import annotations

import json
import mimetypes
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

try:
    from mutagen.id3 import ID3, APIC
    from mutagen.mp3 import MP3
except ImportError:
    print("ERROR: The 'mutagen' package is not installed.")
    print("Install it with: py -m pip install mutagen")
    sys.exit(1)


# ---------------------------------------------------------
# PATHS
# ---------------------------------------------------------

# main.py should be kept in the root of your music app.
PROJECT_FOLDER = Path(__file__).resolve().parent

SONGS_FOLDER = PROJECT_FOLDER / "songs"
COVERS_FOLDER = PROJECT_FOLDER / "covers"
METADATA_FILE = PROJECT_FOLDER / "metadata.json"

# Existing app.js converts /music/ paths to songs/ paths.
# Therefore, keep this URL format in metadata.json.
AUDIO_URL_PREFIX = "/music/"
COVER_URL_PREFIX = "/covers/"
DEFAULT_COVER = "/covers/default.jpg"


# ---------------------------------------------------------
# SMALL HELPERS
# ---------------------------------------------------------

def get_first_tag(tags: Any, tag_name: str, fallback: str = "Unknown") -> str:
    """Return the first text value for an ID3 tag."""
    try:
        frame = tags.get(tag_name)
        if frame is None:
            return fallback

        value = frame.text[0] if getattr(frame, "text", None) else frame
        value = str(value).strip()

        return value if value else fallback
    except Exception:
        return fallback


def normalized_audio_path(value: Any) -> str:
    """
    Normalize old and new metadata paths so these are treated as
    the same song:
        /music/song.mp3
        songs/song.mp3
        /songs/song.mp3
    """
    path = str(value or "").replace("\\", "/").strip()

    if path.startswith(AUDIO_URL_PREFIX):
        path = path[len(AUDIO_URL_PREFIX):]
    elif path.startswith("/songs/"):
        path = path[len("/songs/"):]
    elif path.startswith("songs/"):
        path = path[len("songs/"):]
    else:
        path = path.lstrip("/")

    return path.casefold()


def extract_embedded_cover(tags: Any, audio_filename: str) -> str:
    """
    Extract the first embedded album image.
    If no image exists, use the app's default cover.
    """
    try:
        for picture in tags.values():
            if not isinstance(picture, APIC):
                continue

            mime = (picture.mime or "").lower()
            extension = mimetypes.guess_extension(mime) if mime else None

            # Some MP3 files report an uncommon/unknown MIME type.
            if extension not in {".jpg", ".jpeg", ".png", ".webp"}:
                extension = ".jpg"

            cover_filename = f"{Path(audio_filename).stem}{extension}"
            cover_path = COVERS_FOLDER / cover_filename

            # Do not overwrite an existing cover file.
            if not cover_path.exists():
                with cover_path.open("wb") as image_file:
                    image_file.write(picture.data)

            return f"{COVER_URL_PREFIX}{cover_filename}"

    except Exception as error:
        print(f"  WARNING: Could not extract album art: {error}")

    return DEFAULT_COVER


def make_song_record(mp3_path: Path) -> dict[str, str] | None:
    """Read one MP3 and return the metadata object used by the PWA."""
    print(f"Reading: {mp3_path.name}")

    try:
        # Parse audio information first; this also confirms that the file
        # is a readable MP3.
        MP3(mp3_path)

        try:
            tags = ID3(mp3_path)
        except Exception:
            # A valid MP3 may have no ID3 tags.
            tags = {}

        title = get_first_tag(tags, "TIT2", mp3_path.stem)

        cover_url = extract_embedded_cover(tags, mp3_path.name)

        return {
            "title": title,
            "Singers": get_first_tag(tags, "TPE1"),
            "album": get_first_tag(tags, "TALB"),
            "albumArtist": get_first_tag(tags, "TPE2"),
            "composer": get_first_tag(tags, "TCOM"),
            "genre": get_first_tag(tags, "TCON"),
            "year": get_first_tag(tags, "TDRC"),
            "track": get_first_tag(tags, "TRCK"),
            "file": f"{AUDIO_URL_PREFIX}{mp3_path.name}",
            "cover": cover_url,
        }

    except Exception as error:
        print(f"  ERROR: Skipped {mp3_path.name}: {error}")
        return None


def load_existing_metadata() -> list[dict[str, Any]]:
    """Load metadata.json without discarding existing song records."""
    if not METADATA_FILE.exists():
        print("ERROR: metadata.json was not found.")
        print(f"Expected location: {METADATA_FILE}")
        sys.exit(1)

    try:
        with METADATA_FILE.open("r", encoding="utf-8-sig") as file:
            data = json.load(file)
    except json.JSONDecodeError as error:
        print("ERROR: metadata.json is not valid JSON.")
        print(f"Details: {error}")
        print("No changes were made.")
        sys.exit(1)

    if not isinstance(data, list):
        print("ERROR: metadata.json must contain a JSON array of song objects.")
        print("No changes were made.")
        sys.exit(1)

    # Preserve all existing entries, including entries with unusual fields.
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            print(f"ERROR: metadata.json entry #{index + 1} is not an object.")
            print("No changes were made.")
            sys.exit(1)

    return data


def save_metadata_safely(data: list[dict[str, Any]]) -> Path:
    """
    Create a timestamp-free .bak copy, then atomically replace metadata.json.
    The backup is metadata.json.bak and is refreshed on each successful run.
    """
    backup_file = METADATA_FILE.with_name("metadata.json.bak")
    temporary_file: Path | None = None

    try:
        # Write a backup of the original file before changing it.
        backup_file.write_bytes(METADATA_FILE.read_bytes())

        # Write the new JSON to a temporary file in the same folder.
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=PROJECT_FOLDER,
            prefix="metadata_",
            suffix=".tmp",
            delete=False,
        ) as temp:
            temporary_file = Path(temp.name)
            json.dump(data, temp, indent=4, ensure_ascii=False)
            temp.write("\n")

        # Replace the original only after the complete JSON was written.
        os.replace(temporary_file, METADATA_FILE)

        return backup_file

    except Exception:
        if temporary_file and temporary_file.exists():
            temporary_file.unlink(missing_ok=True)
        raise


# ---------------------------------------------------------
# MAIN PROCESS
# ---------------------------------------------------------

def main() -> None:
    print("=" * 58)
    print("          MY MUSIC - AUTOMATIC METADATA UPDATER")
    print("=" * 58)
    print(f"Project : {PROJECT_FOLDER}")
    print(f"Songs   : {SONGS_FOLDER}")
    print(f"Metadata: {METADATA_FILE}")
    print()

    if not SONGS_FOLDER.is_dir():
        print("ERROR: The songs folder was not found.")
        print(f"Create this folder: {SONGS_FOLDER}")
        return

    COVERS_FOLDER.mkdir(parents=True, exist_ok=True)

    existing_songs = load_existing_metadata()
    original_count = len(existing_songs)

    # Identify existing songs by their audio filename/path.
    existing_paths = {
        normalized_audio_path(song.get("file"))
        for song in existing_songs
        if song.get("file")
    }

    mp3_files = sorted(
        (
            path for path in SONGS_FOLDER.iterdir()
            if path.is_file() and path.suffix.lower() == ".mp3"
        ),
        key=lambda path: path.name.casefold(),
    )

    if not mp3_files:
        print("No MP3 files were found in the songs folder.")
        print("Existing metadata.json was not changed.")
        return

    added_songs: list[dict[str, str]] = []
    skipped_existing = 0
    failed_files = 0

    print(f"MP3 files found: {len(mp3_files)}")
    print(f"Existing metadata entries: {original_count}")
    print("-" * 58)

    for mp3_path in mp3_files:
        relative_name = mp3_path.name.casefold()

        if relative_name in existing_paths:
            skipped_existing += 1
            print(f"Already in metadata: {mp3_path.name}")
            continue

        record = make_song_record(mp3_path)

        if record is None:
            failed_files += 1
            continue

        added_songs.append(record)
        existing_paths.add(relative_name)

    if not added_songs:
        print()
        print("No new songs to add.")
        print("metadata.json was left unchanged.")
        print(f"Already present: {skipped_existing}")
        print(f"Failed to read: {failed_files}")
        return

    # Preserve all old entries and append only new entries.
    updated_songs = existing_songs + added_songs

    try:
        backup_file = save_metadata_safely(updated_songs)
    except Exception as error:
        print()
        print(f"ERROR: Could not save metadata.json: {error}")
        print("Your original metadata.json should remain unchanged.")
        return

    print()
    print("=" * 58)
    print("                 UPDATE COMPLETED")
    print("=" * 58)
    print(f"Existing entries preserved : {original_count}")
    print(f"New songs added             : {len(added_songs)}")
    print(f"Already present             : {skipped_existing}")
    print(f"Files skipped due to errors : {failed_files}")
    print(f"Total metadata entries      : {len(updated_songs)}")
    print(f"Updated file                : {METADATA_FILE}")
    print(f"Backup                      : {backup_file}")
    print()
    print("Your app reads metadata.json, so no JavaScript changes are needed.")
    print("Review the updated file, then deploy your changes to GitHub.")


if __name__ == "__main__":
    main()
