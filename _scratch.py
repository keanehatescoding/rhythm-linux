import tempfile, os
from rhythm_linux.stats import TrackStats

def test_bad():
    p = tempfile.NamedTemporaryFile(suffix='.json', delete=False)
    p.write(b'{"/a.mp3": {"rating": "bad", "plays": "x", "last_played": 123}}')
    p.close()
    s = TrackStats(p.name)
    s.load()
    print('rating', s.rating('/a.mp3'))
    print('plays', s.plays('/a.mp3'))
    print('last_played', s.last_played('/a.mp3'))
    os.unlink(p.name)
