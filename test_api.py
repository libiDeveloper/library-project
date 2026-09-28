from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

# ================= USERS =================

def test_get_users(client):
    response = client.get("/api/users/")
    assert response.status_code == 200


def test_get_user_by_phone(client):
    response = client.get("/api/users/by_phone/0500000000")
    assert response.status_code in [200, 404]


# ================= HOTELS =================

def test_get_hotels(client):
    response = client.get("/api/hotels/")
    assert response.status_code == 200


# ================= ROOMS =================

def test_get_rooms(client):
    response = client.get("/api/rooms/")
    assert response.status_code == 200


# ================= VACATIONS =================

def test_get_vacations(client):
    response = client.get("/api/vacations/")
    assert response.status_code == 200


# ================= GROUPS =================

def test_get_groups(client):
    response = client.get("/api/groups/")
    assert response.status_code == 200


# ================= GROUP MEMBERS =================

def test_get_group_members(client):
    response = client.get("/api/group-members/group/1")
    assert response.status_code in [200, 404]


# ================= WORKERS =================

def test_get_workers(client):
    response = client.get("/api/workers/")
    assert response.status_code == 200


# ================= PERMISSIONS =================

def test_get_permissions(client):
    response = client.get("/api/permissions/")
    assert response.status_code == 200


# ================= VACATIONERS CUSTOMERS =================

def test_get_vacationers(client):
    response = client.get("/api/vacationers-customers/unassigned")
    assert response.status_code == 200


# ================= PREFERENCES =================

def test_get_preferences(client):
    response = client.get("/api/preferences/")
    assert response.status_code == 200