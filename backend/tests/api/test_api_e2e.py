import asyncio
import os
import uuid
from datetime import datetime, time, timedelta

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
import pytest
import pytest_asyncio

django.setup()

from django.utils import timezone
from django.db import connection
from playwright.async_api import async_playwright


BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000")
STUDENT_A = "52200001"
STUDENT_B = "52200002"
STUDENT_PASSWORD = "Student@12345"


@pytest_asyncio.fixture
async def playwright_api():
    async with async_playwright() as playwright:
        yield playwright


async def login(playwright, username=STUDENT_A):
    context = await playwright.request.new_context(base_url=BASE_URL)
    response = await context.post(
        "/api/v1/auth/login",
        data={"username": username, "password": STUDENT_PASSWORD},
    )
    assert response.status == 200
    data = await response.json()
    await context.dispose()
    return await playwright.request.new_context(
        base_url=BASE_URL,
        extra_http_headers={"Authorization": f"Bearer {data['access']}"},
    )


async def login_staff(playwright):
    context = await playwright.request.new_context(base_url=BASE_URL)
    response = await context.post(
        "/api/v1/auth/login",
        data={"username": "admin01", "password": "Admin@12345"},
    )
    assert response.status == 200
    data = await response.json()
    await context.dispose()
    return await playwright.request.new_context(
        base_url=BASE_URL,
        extra_http_headers={"Authorization": f"Bearer {data['access']}"},
    )


def iso_local(value):
    return timezone.localtime(value).isoformat()


@pytest.mark.asyncio
async def test_TC_ROOM_SEARCH_01(playwright_api):
    student = await login(playwright_api)
    target_date = (timezone.localdate() + timedelta(days=1)).isoformat()
    response = await student.get("/api/v1/rooms/available", params={"date": target_date})
    assert response.status == 200
    data = await response.json()
    assert data["date"] == target_date
    assert data["rooms"]
    assert all(len(room["slots"]) == 14 for room in data["rooms"])
    assert all("resources" in room for room in data["rooms"])
    await student.dispose()


@pytest.mark.asyncio
async def test_hardware_inventory_and_persistent_notifications(playwright_api):
    student_a = await login(playwright_api, STUDENT_A)
    student_b = await login(playwright_api, STUDENT_B)
    resources_response = await student_a.get("/api/v1/rooms/resources")
    assert resources_response.status == 200
    resources = await resources_response.json()
    assert resources
    assert all(resource["total_quantity"] >= resource["operational_quantity"] for resource in resources)
    assert all(resource["room_name"] for resource in resources)
    room_resource_response = await student_a.get(
        "/api/v1/rooms/resources", params={"room_id": resources[0]["room_id"]}
    )
    assert room_resource_response.status == 200
    assert all(
        resource["room_id"] == resources[0]["room_id"]
        for resource in await room_resource_response.json()
    )

    target_day = timezone.localdate() + timedelta(days=95)
    rooms_response = await student_a.get(
        "/api/v1/rooms/available", params={"date": target_day.isoformat()}
    )
    rooms = (await rooms_response.json())["rooms"]
    room = next(
        room for room in rooms
        if room["status"] == "AVAILABLE" and room["slots"][2]["status"] == "AVAILABLE"
        and room["slots"][3]["status"] == "AVAILABLE"
        and any(
            resource["status"] == "AVAILABLE" and resource["available_by_slot"][2] > 0
            for resource in room["resources"]
        )
    )
    resource = next(
        resource for resource in room["resources"]
        if resource["status"] == "AVAILABLE" and resource["available_by_slot"][2] > 0
    )
    start = timezone.make_aware(datetime.combine(target_day, time(hour=9)))
    created = await student_a.post(
        "/api/v1/reservations",
        data={
            "room_id": room["id"],
            "start_time": iso_local(start),
            "end_time": iso_local(start + timedelta(hours=2)),
            "resources": [{"resource_id": resource["id"], "quantity": 1}],
        },
    )
    assert created.status == 201
    created_data = await created.json()
    assert created_data["resources"] == [
        {"resource_id": resource["id"], "name": resource["name"], "quantity": 1}
    ]
    current_rooms = await student_a.get(
        "/api/v1/rooms/available", params={"date": target_day.isoformat()}
    )
    current_room = next(
        item for item in (await current_rooms.json())["rooms"] if item["id"] == room["id"]
    )
    current_resource = next(item for item in current_room["resources"] if item["id"] == resource["id"])
    assert current_resource["available_by_slot"][2:4] == [
        resource["operational_quantity"] - 1
    ] * 2
    staff = await login_staff(playwright_api)
    other_room_id = next(item["id"] for item in rooms if item["id"] != room["id"])
    move_reserved_resource = await staff.patch(
        f"/api/v1/rooms/resources/{resource['id']}",
        data={"room_id": other_room_id},
    )
    assert move_reserved_resource.status == 400
    await staff.dispose()

    feed = await student_a.get("/api/v1/notifications/me")
    assert feed.status == 200
    feed_data = await feed.json()
    notification = next(
        item for item in feed_data["notifications"]
        if item["reservation_id"] == created_data["id"]
    )
    assert notification["kind"] == "BOOKING_CONFIRMED"
    assert feed_data["unread_count"] >= 1
    assert feed_data["poll_interval_seconds"] == 15

    marked = await student_a.post(f"/api/v1/notifications/{notification['id']}/read", data={})
    assert marked.status == 200
    assert (await marked.json())["read_at"] is not None
    foreign_read = await student_b.post(f"/api/v1/notifications/{notification['id']}/read", data={})
    assert foreign_read.status == 404

    cancelled = await student_a.post(f"/api/v1/reservations/{created_data['id']}/cancel", data={})
    assert cancelled.status == 200
    released_rooms = await student_a.get(
        "/api/v1/rooms/available", params={"date": target_day.isoformat()}
    )
    released_room = next(
        item for item in (await released_rooms.json())["rooms"] if item["id"] == room["id"]
    )
    released_resource = next(item for item in released_room["resources"] if item["id"] == resource["id"])
    assert released_resource["available_by_slot"][2:4] == [
        resource["operational_quantity"]
    ] * 2
    updated_feed = await student_a.get("/api/v1/notifications/me")
    updated_notifications = (await updated_feed.json())["notifications"]
    assert any(item["kind"] == "BOOKING_CANCELLED" for item in updated_notifications)
    await student_a.dispose()
    await student_b.dispose()


@pytest.mark.asyncio
async def test_TC_BOOKING_CONCURRENCY_02(playwright_api):
    if connection.vendor != "postgresql":
        pytest.skip("Đặt đồng thời cần PostgreSQL để kiểm chứng khóa dòng.")
    student_a = await login(playwright_api, STUDENT_A)
    student_b = await login(playwright_api, STUDENT_B)
    room_response = await student_a.get(
        "/api/v1/rooms/available", params={"date": (timezone.localdate() + timedelta(days=35)).isoformat()}
    )
    rooms = (await room_response.json())["rooms"]
    room_id = next(
        room["id"] for room in rooms
        if room["status"] == "AVAILABLE" and room["slots"][0]["status"] == "AVAILABLE"
    )
    results = []
    run_day_offset = 100 + (uuid.uuid4().int % 3000)
    for attempt in range(20):
        selected_day = timezone.localdate() + timedelta(days=run_day_offset + attempt)
        local_start = timezone.make_aware(datetime.combine(selected_day, time(hour=7)))
        local_end = local_start + timedelta(hours=1)
        payload = {"room_id": room_id, "start_time": iso_local(local_start), "end_time": iso_local(local_end)}
        responses = await asyncio.gather(
            student_a.post("/api/v1/reservations", data=payload),
            student_b.post("/api/v1/reservations", data=payload),
        )
        statuses = sorted(response.status for response in responses)
        assert statuses == [201, 409]
        results.append(statuses)
    assert len(results) == 20
    await student_a.dispose()
    await student_b.dispose()


@pytest.mark.asyncio
async def test_TC_QR_CHECKIN_VALIDATE_03(playwright_api):
    student_a = await login(playwright_api, STUDENT_A)
    student_b = await login(playwright_api, STUDENT_B)
    admin = await login_staff(playwright_api)
    now = timezone.localtime(timezone.now())
    if now.hour < 7 or now.hour >= 21:
        pytest.skip("Luồng check-in thành công cần chạy trong giờ hoạt động 07:00–21:00.")
    start = now + timedelta(seconds=5)
    end = start + timedelta(minutes=10)
    if end.time() > time(hour=21):
        pytest.skip("Không còn đủ thời lượng trước khi phòng đóng cửa.")

    room_response = await student_a.get(
        "/api/v1/rooms/available", params={"date": start.date().isoformat()}
    )
    rooms = (await room_response.json())["rooms"]
    slot_index = start.hour - 7
    room_id = next(
        room["id"] for room in rooms
        if room["status"] == "AVAILABLE"
        and room["slots"][slot_index]["status"] in ("AVAILABLE", "PAST")
    )
    booking = await student_a.post(
        "/api/v1/reservations",
        data={"room_id": room_id, "start_time": iso_local(start), "end_time": iso_local(end)},
    )
    assert booking.status == 201
    reservation_id = (await booking.json())["id"]
    wait_seconds = max(0, (start - timezone.localtime(timezone.now())).total_seconds())
    await asyncio.sleep(wait_seconds + 1)

    qr_response = await student_a.get(f"/api/v1/reservations/{reservation_id}/qr")
    assert qr_response.status == 200
    token = (await qr_response.json())["token"]
    foreign_attempt = await student_b.post("/api/v1/checkin/qr", data={"token": token})
    assert foreign_attempt.status == 403

    checked_in = await admin.post("/api/v1/checkin/qr", data={"token": token})
    assert checked_in.status == 200
    assert (await checked_in.json())["status"] == "CHECKED_IN"
    checkin_notifications = await student_a.get("/api/v1/notifications/me")
    assert any(
        item["kind"] == "CHECKIN_SUCCESS"
        for item in (await checkin_notifications.json())["notifications"]
    )
    replay = await admin.post("/api/v1/checkin/qr", data={"token": token})
    assert replay.status == 400
    await student_a.dispose()
    await student_b.dispose()
    await admin.dispose()


@pytest.mark.asyncio
async def test_auth_admin_permission_and_idor(playwright_api):
    anonymous = await playwright_api.request.new_context(base_url=BASE_URL)
    unauthenticated = await anonymous.get(
        "/api/v1/rooms/available", params={"date": timezone.localdate().isoformat()}
    )
    assert unauthenticated.status == 401
    await anonymous.dispose()

    student_a = await login(playwright_api, STUDENT_A)
    student_b = await login(playwright_api, STUDENT_B)
    admin_login = await playwright_api.request.new_context(base_url=BASE_URL)
    admin_response = await admin_login.post(
        "/api/v1/auth/login", data={"username": "admin01", "password": "Admin@12345"}
    )
    assert admin_response.status == 200
    admin_data = await admin_response.json()
    admin = await playwright_api.request.new_context(
        base_url=BASE_URL,
        extra_http_headers={"Authorization": f"Bearer {admin_data['access']}"},
    )
    forbidden = await student_a.get(
        "/api/v1/admin/reports", params={"from": timezone.localdate().isoformat(), "to": timezone.localdate().isoformat()}
    )
    assert forbidden.status == 403

    target_day = timezone.localdate() + timedelta(days=90)
    start = timezone.make_aware(datetime.combine(target_day, time(hour=8)))
    end = start + timedelta(hours=1)
    rooms_response = await student_b.get(
        "/api/v1/rooms/available", params={"date": target_day.isoformat()}
    )
    rooms = (await rooms_response.json())["rooms"]
    room_id = next(
        room["id"] for room in rooms
        if room["status"] == "AVAILABLE" and room["slots"][1]["status"] == "AVAILABLE"
    )
    created = await student_b.post(
        "/api/v1/reservations",
        data={"room_id": room_id, "start_time": iso_local(start), "end_time": iso_local(end)},
    )
    assert created.status == 201
    reservation_id = (await created.json())["id"]
    cancel_other = await student_a.post(f"/api/v1/reservations/{reservation_id}/cancel", data={})
    qr_other = await student_a.get(f"/api/v1/reservations/{reservation_id}/qr")
    assert cancel_other.status == 404
    assert qr_other.status == 404
    admin_report = await admin.get(
        "/api/v1/admin/reports", params={"from": target_day.isoformat(), "to": target_day.isoformat()}
    )
    assert admin_report.status == 200
    student_resource_create = await student_a.post(
        "/api/v1/rooms/resources",
        data={
            "room_id": room_id, "name": "Student cannot create", "category": "Test",
            "total_quantity": 1, "operational_quantity": 1, "status": "AVAILABLE",
        },
    )
    assert student_resource_create.status == 403
    managed_resource = await admin.post(
        "/api/v1/rooms/resources",
        data={
            "room_id": room_id, "name": f"Managed resource {uuid.uuid4().hex[:8]}", "category": "Test",
            "total_quantity": 2, "operational_quantity": 2, "status": "AVAILABLE",
        },
    )
    assert managed_resource.status == 201
    resource_id = (await managed_resource.json())["id"]
    managed_update = await admin.patch(
        f"/api/v1/rooms/resources/{resource_id}",
        data={"operational_quantity": 1},
    )
    assert managed_update.status == 200
    assert (await managed_update.json())["operational_quantity"] == 1
    await student_a.dispose()
    await student_b.dispose()
    await admin_login.dispose()
    await admin.dispose()
