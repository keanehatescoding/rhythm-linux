"""Damaged data files are kept as .json.bak and the app starts with empty data."""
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


def test_playlist_with_non_list_entries_is_backed_up_and_starts_empty(tmp_path):
    path = tmp_path / "playlists.json"
    path.write_text('{"Road": "/m/a.mp3"}', encoding="utf-8")

    store = PlaylistStore(path)
    store.load()

    assert store.names() == []
    assert (tmp_path / "playlists.json.bak").read_text(encoding="utf-8") == '{"Road": "/m/a.mp3"}'
    assert not path.exists()
