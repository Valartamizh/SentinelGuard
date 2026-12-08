from datetime import datetime, timedelta
from src.config import ANALYSIS_POLICY
from src.detection.peer_baseline import compare, FEATURES

T = datetime(2026, 1, 10, 12)
POLICY = {**ANALYSIS_POLICY, "grouping": "department", "minPeers": 2, "minWindowsPerPeer": 3}


def window(user, department, count, offset):
    start = T + timedelta(minutes=15 * offset)
    return dict(employee_id=user, department_id=department, device_id=f"{user}-{offset % 2}",
                window_start=start, window_end=start + timedelta(minutes=15),
                event_count=1, features_json=dict.fromkeys(FEATURES, count))


def test_subject_and_future_excluded_and_people_weighted_equally():
    target = window("target", "a", 15, 0)
    rows = [window("p1","a",2,i) for i in range(-10,0)] + [window("p2","a",4,i) for i in range(-3,0)]
    expected = compare(target, rows, POLICY)
    contamination = [window("target","a",999,i) for i in range(-12,0)]
    contamination += [window("other","b",999,i) for i in range(-3,0)]
    contamination += [window("p1","a",999,i) for i in (0,1,2,-9999)]
    assert compare(target, reversed(rows + contamination), POLICY) == expected
    assert (expected["peerCount"], expected["windowCount"]) == (2,13)
    assert all(f["median"] == 3 and f["mad"] == 1 and f["unusual"] for f in expected["features"])
    assert compare(target, rows[:10], POLICY)["features"] == []


def test_organization_group_and_thin_peer():
    target = window("target","a",8,0)
    rows = [window(user,dept,2,i) for user,dept in [("a","a"),("b","b")] for i in (-3,-2,-1)]
    assert compare(target, rows, POLICY)["status"] == "INSUFFICIENT_PEERS"
    organization = {**POLICY, "grouping": "organization"}
    assert compare(target, rows, organization)["status"] == "AVAILABLE"
    assert compare(target, rows[:-1], organization)["status"] == "INSUFFICIENT_PEERS"
