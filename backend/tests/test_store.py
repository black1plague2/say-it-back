import pytest

from app.store import SessionStore, StoreFull


class Clock:
    t = 1000.0
    def __call__(self):
        return self.t


def test_add_get_and_unknown():
    st = SessionStore(ttl=1800, cap=3, clock=Clock())
    sid = st.add("obj")
    assert st.get(sid) == "obj"
    assert st.get("nope") is None


def test_expiry_after_ttl_and_touch_extends():
    c = Clock()
    st = SessionStore(ttl=1800, cap=3, clock=c)
    sid = st.add("a")
    c.t += 1000
    assert st.get(sid) == "a"
    c.t += 1000          # 2000 since create, 1000 since last touch
    assert st.get(sid) == "a"
    c.t += 1801
    assert st.get(sid) is None


def test_cap_rejects_when_full_but_frees_expired():
    c = Clock()
    st = SessionStore(ttl=100, cap=2, clock=c)
    st.add("a"); st.add("b")
    with pytest.raises(StoreFull):
        st.add("c")
    c.t += 101
    st.add("c")
    assert len(st) == 1
