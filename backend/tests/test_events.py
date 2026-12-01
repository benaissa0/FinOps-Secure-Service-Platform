from app.core.events import EventBus, EVENT_TYPES

from app.core.events import EventBus


def test_event_envelope():
    b = EventBus()
    seen = []
    b.subscribe(lambda e, g: seen.append((e, g)))
    e1 = b.publish("session.created", "s1", {"ok": True})
    e2 = b.publish("message.user", "s1", {"text": "bonjour"})
    e3 = b.publish("session.created", "s2", {"ok": True})
    assert e1.v == 1 and e1.seq == 1
    assert e2.seq == 2 and e3.seq == 1  # per-session monotonic
    assert seen[0][1] < seen[1][1] < seen[2][1]  # gseq global order
    assert e1.type in EVENT_TYPES


def test_seq_monotonic_per_session():
    b = EventBus()
    seqs = [b.publish("message.user", "sx", {"n": i}).seq for i in range(5)]
    assert seqs == [1, 2, 3, 4, 5]


def test_unregistered_type_rejected():
    b = EventBus()
    try:
        b.publish("not_a_type", "s", {})
        assert False, "should have raised"
    except ValueError:
        pass
