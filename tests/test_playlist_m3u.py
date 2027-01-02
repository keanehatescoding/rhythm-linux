import pytest

from rhythm_linux.playlists import PlaylistStore


@pytest.fixture
def music(tmp_path):
    folder = tmp_path / "music"
    folder.mkdir()
    for name in ("a.mp3", "b.mp3"):
        (folder / name).write_bytes(b"x")
    return folder


def test_export_then_import_round_trips(tmp_path, music):
    store = PlaylistStore(tmp_path / "p.json")
    store.load()
    store.create("Road")
    store.add_track("Road", str(music / "b.mp3"))
    store.add_track("Road", str(music / "a.mp3"))
    out = tmp_path / "road.m3u"
    store.export_m3u("Road", out)
    assert out.read_text().splitlines()[0] == "#EXTM3U"

    other = PlaylistStore(tmp_path / "q.json")
    other.load()
    assert other.import_m3u(out) == 0
    assert other.names() == ["road"]
    assert other.tracks("road") == [str(music / "b.mp3"), str(music / "a.mp3")]


def test_import_resolves_relative_paths_and_skips_missing(tmp_path, music):
    m3u = music / "list.m3u"
    m3u.write_text("#EXTM3U\n#EXTINF:1,x\na.mp3\n\ngone.mp3\n", encoding="utf-8")
    store = PlaylistStore(tmp_path / "p.json")
    store.load()
    assert store.import_m3u(m3u, name="Mix") == 1
    assert store.tracks("Mix") == [str(music / "a.mp3")]


def test_import_refuses_existing_name(tmp_path, music):
    m3u = music / "list.m3u"
    m3u.write_text("a.mp3\n", encoding="utf-8")
    store = PlaylistStore(tmp_path / "p.json")
    store.load()
    store.create("Mix")
    with pytest.raises(ValueError):
        store.import_m3u(m3u, name="Mix")


def test_import_reads_first_entry_after_a_byte_order_mark(tmp_path, music):
    # Windows tools often write .m3u8 files with a UTF-8 BOM before the first line.
    m3u = music / "list.m3u8"
    m3u.write_bytes(f"\ufeff{music / 'a.mp3'}\nb.mp3\n".encode())
    store = PlaylistStore(tmp_path / "p.json")
    store.load()
    assert store.import_m3u(m3u, name="Mix") == 0
    assert store.tracks("Mix") == [str(music / "a.mp3"), str(music / "b.mp3")]


def test_import_treats_bom_before_header_as_header(tmp_path, music):
    m3u = music / "list.m3u8"
    m3u.write_bytes("\ufeff#EXTM3U\na.mp3\n".encode())
    store = PlaylistStore(tmp_path / "p.json")
    store.load()
    assert store.import_m3u(m3u, name="Mix") == 0
    assert store.tracks("Mix") == [str(music / "a.mp3")]


def test_import_accepts_file_uris(tmp_path, music):
    # Rhythmbox, VLC and others export entries as percent-encoded file:// URIs.
    spaced = music / "c d#1.mp3"
    spaced.write_bytes(b"x")
    m3u = tmp_path / "list.m3u"
    m3u.write_text(f"#EXTM3U\n{(music / 'a.mp3').as_uri()}\n{spaced.as_uri()}\n"
                   "file:///nowhere/gone.mp3\n", encoding="utf-8")
    store = PlaylistStore(tmp_path / "p.json")
    store.load()
    assert store.import_m3u(m3u, name="Mix") == 1
    assert store.tracks("Mix") == [str(music / "a.mp3"), str(spaced)]


def test_import_save_failure_leaves_no_playlist_behind(tmp_path, music, monkeypatch):
    m3u = music / "list.m3u"
    m3u.write_text("a.mp3\n", encoding="utf-8")
    store = PlaylistStore(tmp_path / "p.json")
    store.load()

    def fail():
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(store, "save", fail)
    with pytest.raises(OSError):
        store.import_m3u(m3u, name="Mix")
    assert store.names() == []
    monkeypatch.undo()
    # A retry once the disk has room must not be refused as a duplicate.
    assert store.import_m3u(m3u, name="Mix") == 0
    assert store.tracks("Mix") == [str(music / "a.mp3")]


def test_import_keeps_plain_filenames_that_start_with_file_colon(tmp_path, music):
    literal = music / "file:a.mp3"
    literal.write_bytes(b"x")
    m3u = music / "list.m3u"
    m3u.write_text("file:a.mp3\n", encoding="utf-8")
    store = PlaylistStore(tmp_path / "p.json")
    store.load()
    assert store.import_m3u(m3u, name="Mix") == 0
    assert store.tracks("Mix") == [str(literal)]


def test_import_skips_a_malformed_file_uri_and_continues(tmp_path, music):
    m3u = music / "list.m3u"
    m3u.write_text("file://[remote]/a.mp3\nb.mp3\n", encoding="utf-8")
    store = PlaylistStore(tmp_path / "p.json")
    store.load()
    assert store.import_m3u(m3u, name="Mix") == 1
    assert store.tracks("Mix") == [str(music / "b.mp3")]


def test_import_matches_localhost_without_case_sensitivity(tmp_path, music):
    uri = (music / "a.mp3").as_uri().replace("file://", "FILE://LocalHost", 1)
    m3u = tmp_path / "list.m3u"
    m3u.write_text(uri + "\n", encoding="utf-8")
    store = PlaylistStore(tmp_path / "p.json")
    store.load()
    assert store.import_m3u(m3u, name="Mix") == 0
    assert store.tracks("Mix") == [str(music / "a.mp3")]


def test_import_skips_undecodable_percent_escapes(tmp_path, music):
    # %FF is not valid UTF-8; it must not be read as the file named with U+FFFD.
    replacement = music / "\ufffd.mp3"
    replacement.write_bytes(b"x")
    m3u = tmp_path / "list.m3u"
    m3u.write_text(f"{music.as_uri()}/%FF.mp3\n{music.as_uri()}/%EF%BF%BD.mp3\n",
                   encoding="utf-8")
    store = PlaylistStore(tmp_path / "p.json")
    store.load()
    assert store.import_m3u(m3u, name="Mix") == 1
    assert store.tracks("Mix") == [str(replacement)]


@pytest.mark.parametrize("line_break", ["\n", "\r", "\u2028"])
def test_export_refuses_a_path_with_a_line_break(tmp_path, music, line_break):
    store = PlaylistStore(tmp_path / "p.json")
    store.load()
    store.create("Road")
    store.add_track("Road", str(music / f"a{line_break}b.mp3"))
    out = tmp_path / "road.m3u"
    out.write_text("keep me", encoding="utf-8")
    with pytest.raises(ValueError):
        store.export_m3u("Road", out)
    assert out.read_text(encoding="utf-8") == "keep me"


def test_import_rolls_back_when_save_fails(tmp_path, music):
    m3u = music / "list.m3u"
    m3u.write_text("a.mp3\n", encoding="utf-8")
    playlists_path = tmp_path / "playlists.json"
    playlists_path.mkdir()  # make save() fail (os.replace onto a directory)
    store = PlaylistStore(playlists_path)
    store.load()
    with pytest.raises(OSError):
        store.import_m3u(m3u, name="Mix")
    assert store.names() == []
