"""Damaged data files are kept as .json.bak and the app starts with empty data."""
import pytest

from rhythm_linux.playlists import PlaylistStore
from rhythm_linux.settings import Settings
from rhythm_linux.stats import TrackStats


def test_corrupt_playlists_are_backed_up_and_start_empty(tmp_path):
    path = tmp_path / "playlists.json"
    path.write_text("{ not json", encoding="utf-8")

    store = PlaylistStore(path)
    store.load()

    assert store.names() == []
    assert (tmp_path / "playlists.json.bak").read_text(encoding="utf-8") == "{ not json"
    assert not path.exists()


def test_corrupt_stats_are_backed_up_and_start_empty(tmp_path):
    path = tmp_path / "stats.json"
    path.write_text("[1, 2, 3]", encoding="utf-8")  # valid JSON, wrong shape

    stats = TrackStats(path)
    stats.load()

    assert stats.plays("/any/track.mp3") == 0
    assert stats.rating("/any/track.mp3") == 0
    assert (tmp_path / "stats.json.bak").read_text(encoding="utf-8") == "[1, 2, 3]"


def test_corrupt_settings_are_backed_up_and_use_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("nonsense", encoding="utf-8")

    s = Settings(path)
    s.load()

    assert s.volume == 1.0
    assert s.crossfade == 0.0
    assert (tmp_path / "settings.json.bak").read_text(encoding="utf-8") == "nonsense"


def test_settings_that_is_not_an_object_is_backed_up(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("[]", encoding="utf-8")

    s = Settings(path)
    s.load()

    assert s.repeat == "off"
    assert (tmp_path / "settings.json.bak").exists()


def test_saving_after_recovery_writes_a_fresh_file(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("broken", encoding="utf-8")

    s = Settings(path)
    s.load()
    s.volume = 0.5

    again = Settings(path)
    again.load()
    assert again.volume == 0.5
    assert (tmp_path / "settings.json.bak").read_text(encoding="utf-8") == "broken"


def test_unreadable_data_files_start_with_defaults(tmp_path):
    # A data path that is a directory (or unreadable for another OS reason) must not
    # crash startup: RhythmApp.__init__ calls load() unguarded for all three stores.
    settings = Settings(tmp_path / "settings.json")
    (tmp_path / "settings.json").mkdir()
    settings.load()  # must not raise IsADirectoryError
    assert settings.volume == 1.0
    assert settings.music_dir is None

    stats = TrackStats(tmp_path / "stats.json")
    (tmp_path / "stats.json").mkdir()
    stats.load()
    assert stats.plays("/any/track.mp3") == 0

    store = PlaylistStore(tmp_path / "playlists.json")
    (tmp_path / "playlists.json").mkdir()
    store.load()
    assert store.names() == []


def test_corrupt_file_that_cannot_be_backed_up_starts_with_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("broken", encoding="utf-8")
    (tmp_path / "settings.json.bak").mkdir()  # the backup move must fail (file onto a directory)

    s = Settings(path)
    s.load()  # must not raise IsADirectoryError from the failed backup

    assert s.volume == 1.0
    assert s.music_dir is None


def test_saving_over_unreadable_files_fails_and_leaves_them_in_place(tmp_path):
    # A path that could not be read at load time must not be replaced by the next
    # save: preserving it fails (a directory cannot be copied), so the save fails.
    settings_path = tmp_path / "settings.json"
    settings_path.mkdir()
    settings = Settings(settings_path)
    settings.load()
    with pytest.raises(OSError):
        settings.volume = 0.5
    assert settings_path.is_dir()

    playlists_path = tmp_path / "playlists.json"
    playlists_path.mkdir()
    store = PlaylistStore(playlists_path)
    store.load()
    with pytest.raises(OSError):
        store.create("Road")
    assert playlists_path.is_dir()

    stats_path = tmp_path / "stats.json"
    stats_path.mkdir()
    stats = TrackStats(stats_path)
    stats.load()
    with pytest.raises(OSError):
        stats.record_play("/m/a.mp3")
    assert stats_path.is_dir()


def test_saving_over_damaged_files_that_could_not_be_backed_up_fails(tmp_path):
    # The backup move failed at load, so the damaged original is still in place
    # and the .json.bak path is blocked: saving must fail and leave it unchanged.
    settings_path = tmp_path / "settings.json"
    settings_path.write_text("broken", encoding="utf-8")
    (tmp_path / "settings.json.bak").mkdir()
    settings = Settings(settings_path)
    settings.load()
    with pytest.raises(OSError):
        settings.volume = 0.5
    assert settings_path.read_text(encoding="utf-8") == "broken"
    assert (tmp_path / "settings.json.bak").is_dir()

    playlists_path = tmp_path / "playlists.json"
    playlists_path.write_text("{ not json", encoding="utf-8")
    (tmp_path / "playlists.json.bak").mkdir()
    store = PlaylistStore(playlists_path)
    store.load()
    with pytest.raises(OSError):
        store.create("Road")
    assert playlists_path.read_text(encoding="utf-8") == "{ not json"

    stats_path = tmp_path / "stats.json"
    stats_path.write_text("broken", encoding="utf-8")
    (tmp_path / "stats.json.bak").mkdir()
    stats = TrackStats(stats_path)
    stats.load()
    with pytest.raises(OSError):
        stats.record_play("/m/a.mp3")
    assert stats_path.read_text(encoding="utf-8") == "broken"


def test_save_preserves_original_once_backing_up_is_possible(tmp_path):
    # Once the blocking .json.bak directory is gone, the next save copies the
    # damaged original aside before replacing it, then no longer touches the backup.
    path = tmp_path / "settings.json"
    path.write_text("broken", encoding="utf-8")
    (tmp_path / "settings.json.bak").mkdir()

    s = Settings(path)
    s.load()
    (tmp_path / "settings.json.bak").rmdir()
    s.volume = 0.5

    assert (tmp_path / "settings.json.bak").read_text(encoding="utf-8") == "broken"
    again = Settings(path)
    again.load()
    assert again.volume == 0.5

    s.volume = 0.7
    assert (tmp_path / "settings.json.bak").read_text(encoding="utf-8") == "broken"


def test_save_proceeds_once_the_unreadable_file_is_gone(tmp_path):
    path = tmp_path / "settings.json"
    path.mkdir()

    s = Settings(path)
    s.load()
    path.rmdir()
    s.volume = 0.5

    again = Settings(path)
    again.load()
    assert again.volume == 0.5


def test_playlist_with_non_list_entries_is_backed_up_and_starts_empty(tmp_path):
    path = tmp_path / "playlists.json"
    path.write_text('{"Road": "/m/a.mp3"}', encoding="utf-8")

    store = PlaylistStore(path)
    store.load()

    assert store.names() == []
    assert (tmp_path / "playlists.json.bak").read_text(encoding="utf-8") == '{"Road": "/m/a.mp3"}'
    assert not path.exists()
