import pytest

from tests.conftest import assert_error_shape, idem, slot

pytestmark = pytest.mark.asyncio
URL = "/reports/usage"


def period(room, hour=10, minutes=60):
    data = slot(room["id"], hour=hour, minutes=minutes)
    return {"period_start": data["starts_at"], "period_end": data["ends_at"]}


async def create_report(admin, room, hour=10, minutes=60):
    response = await admin.post(URL, json=period(room, hour, minutes))
    assert response.status_code == 201, response.text
    report = response.json()
    assert response.headers["Location"].endswith(f"{URL}/{report['id']}")
    return report


def hours(report, room):
    return next(
        item["occupied_hours"] for item in report["items"] if item["resource_id"] == room["id"]
    )


async def reserve(alice, room, hour=10, minutes=60, action="confirm"):
    result = await alice.post("/bookings", json=slot(room["id"], hour, minutes), headers=idem())
    assert result.status_code == 201, result.text
    path = f"/bookings/{result.json()['id']}"
    if action:
        assert (await alice.post(f"{path}/{action}")).status_code == 200
    return path


async def test_empty_inactive_room(admin, inactive_resource):
    assert hours(await create_report(admin, inactive_resource), inactive_resource) == 0


async def test_employee_forbidden(alice, resource):
    assert (await alice.post(URL, json=period(resource))).status_code == 403
    assert (await alice.get(URL)).status_code == 403
    assert (await alice.get(URL + "/1")).status_code == 403


async def test_period_must_be_positive(admin, resource):
    result = await admin.post(URL, json=period(resource, minutes=0))
    assert result.status_code == 422
    assert_error_shape(result.json(), "VALIDATION_ERROR")


async def test_pending_conflict_then_confirmation(admin, alice, resource):
    path = await reserve(alice, resource, action=None)
    result = await admin.post(URL, json=period(resource))
    assert result.status_code == 409
    assert_error_shape(result.json(), "REPORT_PENDING_BOOKINGS")
    assert (await alice.post(path + "/confirm")).status_code == 200
    assert hours(await create_report(admin, resource), resource) == 1


async def test_adjacent_pending_is_outside(admin, alice, resource):
    await reserve(alice, resource, hour=11, action=None)
    assert hours(await create_report(admin, resource), resource) == 0


async def test_cancelled_excluded(admin, alice, resource):
    await reserve(alice, resource, action="cancel")
    assert hours(await create_report(admin, resource), resource) == 0


async def test_clip_both_edges_and_sum(admin, alice, resource):
    await reserve(alice, resource, 9, 90)
    await reserve(alice, resource, 11, 120)
    assert hours(await create_report(admin, resource, 10, 120), resource) == 1.5


async def test_snapshot_survives_cancellation(admin, alice, resource):
    path = await reserve(alice, resource)
    report = await create_report(admin, resource)
    assert (await alice.post(path + "/cancel")).status_code == 200
    saved = (await admin.get(f"{URL}/{report['id']}")).json()
    assert saved["items"] == report["items"]
    assert hours(saved, resource) == 1
    assert hours(await create_report(admin, resource), resource) == 0


async def test_latest_first(admin, resource):
    report = await create_report(admin, resource)
    result = (await admin.get(URL, params={"limit": 1})).json()
    assert result["data"][0]["id"] == report["id"]
    assert result["pagination"]["limit"] == 1


async def test_unknown_report(admin):
    assert (await admin.get(URL + "/999999999999")).status_code == 404
