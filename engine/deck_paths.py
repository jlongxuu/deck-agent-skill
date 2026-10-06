"""Where a deck's own files live (owner ruling 2026-09-17).

A deck has a pptx, which may sit anywhere the consultant wants it (the
Desktop, by default), and it has files that belong to the deck but that the
consultant never opens: the source store and the deck settings. Those live
under the repository, one directory per deck:

    build/pp_io/<deck name>/research/sources.yaml
    build/pp_io/<deck name>/deck_settings.yaml

ONE function derives that directory and everything else asks it. The first
version let each module derive its own path from the pptx's parent; the store
and the settings then pointed at different directories for a Desktop deck,
and a banned-source check read a settings file that was not there - it
refused nothing, and two forbidden sources went into the consultant's store
(2026-09-17). Deriving it twice is how that happens, so it is derived once.
"""
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PP_IO = REPO / "build" / "pp_io"


def deck_name_of(deck_path):
    """The deck's name: the pptx's stem, whatever directory it sits in."""
    return Path(deck_path).stem


def deck_dir(deck_path):
    """build/pp_io/<deck name>/ - the deck's own directory in the repository."""
    return PP_IO / deck_name_of(deck_path)


def source_store_path(deck_path):
    return deck_dir(deck_path) / "research" / "sources.yaml"


def settings_path(deck_path):
    return deck_dir(deck_path) / "deck_settings.yaml"


def backups_dir(deck_path):
    """build/pp_io/<deck name>/backups/ - the copy taken before a page is
    appended, replaced or edited (owner order 2026-10-05). It used to land
    beside the deck, which for a Desktop deck meant the Desktop: sixteen
    wp_part2.bak_* files were sitting there."""
    return deck_dir(deck_path) / "backups"


def previews_dir(deck_path):
    """build/pp_io/<deck name>/previews/ - the PNG kept on disk after a page
    is rendered or edited. The inline preview in the conversation is
    unchanged; this is only the copy that used to litter the Desktop."""
    return deck_dir(deck_path) / "previews"


def keep_newest(directory, pattern, keep):
    """Delete all but the `keep` newest files matching pattern. Returns the
    files removed, newest first among those kept."""
    from pathlib import Path as _P
    d = _P(directory)
    if not d.exists():
        return []
    files = sorted((f for f in d.glob(pattern) if f.is_file()),
                   key=lambda f: f.stat().st_mtime, reverse=True)
    dropped = files[keep:]
    for f in dropped:
        f.unlink(missing_ok=True)
    return dropped


def active_deck_path():
    """The active deck's pptx, or None when no deck is active."""
    from engine.live_deck import load_state
    act = (load_state() or {}).get("active")
    if not act or not act.get("path"):
        return None
    return Path(act["path"])
