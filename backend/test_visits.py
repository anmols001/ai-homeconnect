"""Visit requests: booking, accepting, declining, cancelling, and who is allowed to see or change what."""
from datetime import timedelta

from test_accounts import signup
from test_features import HOME
from visits import now_ist


def at(days, hour=10, minute=0):
    return (now_ist() + timedelta(days=days)).replace(hour=hour, minute=minute, second=0, microsecond=0).isoformat(timespec="minutes")


def setup(prefix):
    o, owner = signup(f"{prefix}owner", "owner")
    t, tenant = signup(f"{prefix}tenant", "tenant")
    return o, owner, t, tenant, o.post("/listings", json=HOME).json()["id"]


def test_booking_rules():
    o, _, t, _, lid = setup("vb")
    assert o.post(f"/listings/{lid}/visit", json={"slot": at(1)}).status_code == 403  # owners do not book visits
    assert t.post("/listings/1/visit", json={"slot": at(1)}).status_code == 422  # listing 1 is sample data with no owner
    assert t.post("/listings/999999/visit", json={"slot": at(1)}).status_code == 404
    for bad in (at(-1), at(40), at(1, 10, 15), at(1, 21), at(1, 7, 30)):  # past, too far, odd minute, too late, too early
        assert t.post(f"/listings/{lid}/visit", json={"slot": bad}).status_code == 422, bad
    assert t.post(f"/listings/{lid}/visit", json={"slot": at(1), "note": "Coming with my sister"}).status_code == 200
    assert t.post(f"/listings/{lid}/visit", json={"slot": at(2)}).status_code == 409  # one open request per home


def test_accept_shares_contact_only_after():
    o, owner, t, tenant, lid = setup("va")
    vid = t.post(f"/listings/{lid}/visit", json={"slot": at(1)}).json()["id"]
    mine, theirs = t.get("/visits").json()[0], o.get("/visits").json()[0]
    assert mine["status"] == theirs["status"] == "requested" and mine["other_email"] is None and theirs["other_email"] is None
    assert theirs["other_name"] == "vatenant" and mine["other_name"] == "vaowner"

    stranger, _ = signup("vastranger", "owner")
    assert stranger.post(f"/visits/{vid}/respond", json={"accept": True}).status_code == 404  # not their home
    assert t.post(f"/visits/{vid}/respond", json={"accept": True}).status_code == 404  # tenants cannot accept their own request
    assert o.post(f"/visits/{vid}/respond", json={"accept": True}).status_code == 200
    assert t.get("/visits").json()[0]["other_email"] == "vaowner@example.com"
    assert o.get("/visits").json()[0]["other_email"] == "vatenant@example.com"
    assert o.post(f"/visits/{vid}/respond", json={"accept": False}).status_code == 409  # already decided

    other_tenant, _ = signup("vaother", "tenant")
    assert other_tenant.post(f"/visits/{vid}/cancel").status_code == 404
    assert other_tenant.get("/visits").json() == []


def test_decline_cancel_and_clashes():
    o, _, t1, _, lid = setup("vc")
    lid2 = o.post("/listings", json=HOME).json()["id"]
    t2, _ = signup("vctenant2", "tenant")
    v1 = t1.post(f"/listings/{lid}/visit", json={"slot": at(3)}).json()["id"]
    v2 = t2.post(f"/listings/{lid2}/visit", json={"slot": at(3)}).json()["id"]  # same time, the owner's other home
    assert o.post(f"/visits/{v1}/respond", json={"accept": True}).status_code == 200
    assert o.post(f"/visits/{v2}/respond", json={"accept": True}).status_code == 409  # the owner cannot be in two places
    assert o.post(f"/visits/{v2}/respond", json={"accept": False}).status_code == 200
    assert t2.post(f"/visits/{v2}/cancel").status_code == 409  # already declined
    assert t1.post(f"/visits/{v1}/cancel").status_code == 200
    assert t1.get("/visits").json()[0]["status"] == "cancelled"
    assert t1.post(f"/listings/{lid}/visit", json={"slot": at(4)}).status_code == 200  # can ask again after cancelling
    assert t2.post(f"/listings/{lid2}/visit", json={"slot": at(5)}).status_code == 200  # and after a decline


def test_open_request_limit():
    o, _, t, _, _ = setup("vd")
    ids = [o.post("/listings", json=HOME).json()["id"] for _ in range(6)]
    codes = [t.post(f"/listings/{i}/visit", json={"slot": at(1)}).status_code for i in ids]
    assert codes == [200] * 5 + [429]
