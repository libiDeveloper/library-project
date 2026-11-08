from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def assert_ok(response, expected_status=(200,)):
    assert response.status_code in expected_status, (
        f"Expected {expected_status}, got {response.status_code}: {response.text}"
    )


def test_root_endpoint(client):
    response = client.get("/")
    assert_ok(response)


def test_openapi_schema(client):
    response = client.get("/openapi.json")
    assert_ok(response)


def test_users_endpoints(client):
    assert_ok(client.get("/api/users/"))
    assert_ok(client.get("/api/users/1"), expected_status=(200, 404))
    assert_ok(client.get("/api/users/phone/0500000000"), expected_status=(200, 404))
    assert_ok(client.get("/api/users/search?name=a"))
    assert_ok(client.get("/api/users/credit/high"))


def test_hotels_endpoints(client):
    assert_ok(client.get("/api/hotels/"))
    assert_ok(client.get("/api/hotels/1"), expected_status=(200, 404))
    assert_ok(client.get("/api/hotels/city?address=a"))
    assert_ok(client.get("/api/hotels/kosher"))
    assert_ok(client.get("/api/hotels/available-rooms"))


def test_rooms_endpoints(client):
    assert_ok(client.get("/api/rooms/"))
    assert_ok(client.get("/api/rooms/1"), expected_status=(200, 404))
    assert_ok(client.get("/api/rooms/hotel/1"), expected_status=(200, 404))
    assert_ok(client.get("/api/rooms/beds/1"))
    assert_ok(client.get("/api/rooms/floor/1"))


def test_vacations_endpoints(client):
    assert_ok(client.get("/api/vacations/"))
    assert_ok(client.get("/api/vacations/1"), expected_status=(200, 404))
    assert_ok(client.get("/api/vacations/active"))
    assert_ok(client.get("/api/vacations/future"))
    assert_ok(client.get("/api/vacations/hotel/1"), expected_status=(200, 404))


def test_groups_endpoints(client):
    assert_ok(client.get("/api/groups/"))
    assert_ok(client.get("/api/groups/1"), expected_status=(200, 404))
    assert_ok(client.get("/api/groups/vacation/1"), expected_status=(200, 404))
    assert_ok(client.get("/api/groups/size/1"))


def test_group_members_endpoints(client):
    assert_ok(client.get("/api/group-members/"))
    assert_ok(client.get("/api/group-members/group/1"), expected_status=(200, 404))


def test_workers_endpoints(client):
    assert_ok(client.get("/api/workers/"))
    assert_ok(client.get("/api/workers/email/test@example.com"), expected_status=(200, 404))
    assert_ok(client.get("/api/workers/active"))


def test_permissions_endpoints(client):
    assert_ok(client.get("/api/permissions/"))
    assert_ok(client.get("/api/permissions/type/ADMIN"), expected_status=(200, 404))


def test_preferences_endpoints(client):
    assert_ok(client.get("/api/preferences/"))
    assert_ok(client.get("/api/preferences/1"), expected_status=(200, 404))
    assert_ok(client.get("/api/preferences/search/a"))
    assert_ok(client.get("/api/preferences/type/SEA_VIEW"), expected_status=(200, 404))


def test_placements_endpoints(client):
    assert_ok(client.get("/api/placements/room/1"), expected_status=(200, 404))
    assert_ok(client.get("/api/placements/vacation/1"), expected_status=(200, 404))
    assert_ok(client.get("/api/placements/available"))


def test_customer_preferences_endpoints(client):
    assert_ok(client.get("/api/customer-preferences/"))
    assert_ok(client.get("/api/customer-preferences/user/1"), expected_status=(200, 404))


def test_hotel_preferences_endpoints(client):
    assert_ok(client.get("/api/hotel-preferences/"))
    assert_ok(client.get("/api/hotel-preferences/hotel/1"), expected_status=(200, 404))


def test_room_preferences_endpoints(client):
    assert_ok(client.get("/api/room-preferences/"))
    assert_ok(client.get("/api/room-preferences/room/1"), expected_status=(200, 404))


def test_partner_requests_endpoints(client):
    assert_ok(client.get("/api/partner-requests/"))
    assert_ok(client.get("/api/partner-requests/user/1"), expected_status=(200, 404))


def test_vacationers_customers_endpoints(client):
    assert_ok(client.get("/api/vacationers-customers/"))
    assert_ok(client.get("/api/vacationers-customers/unassigned"))
    assert_ok(client.get("/api/vacationers-customers/assigned"))
