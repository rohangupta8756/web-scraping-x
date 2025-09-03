
import fakeredis, os, pickle
from src.processors.deduper import is_duplicate, LSH_PATH
# use fakeredis to simulate redis in-memory for tests
def test_exact_duplicate(tmp_path, monkeypatch):
    # monkeypatch redis client inside module to fakeredis
    import src.processors.deduper as ded
    fake = fakeredis.FakeRedis()
    ded.r = fake
    # ensure LSH path in tmp
    lp = tmp_path / 'lsh.pickle'
    monkeypatch.setenv('LSH_PATH', str(lp))
    # first add should be False (not duplicate)
    assert not ded.is_duplicate('t1', 'hello world')
    # second time should be duplicate by id
    assert ded.is_duplicate('t1', 'hello world')
