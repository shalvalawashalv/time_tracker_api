import pytest
from uuid import UUID, uuid4


async def test_get_activity_invalid_uuid(client):
    response = await client.get("/activities/not-a-uuid")

    assert response.status_code == 422


@pytest.mark.parametrize("name", [(""), (" "), ("A"*201),])
async def test_create_activity_invalid_name(client, name):
    response = await client.post("/activities/", json={"name": name})

    assert response.status_code == 422


async def test_create_activity_success(db_client):
    name = f"Odrik-{uuid4()}"
    payload = {"name": name}
    created_response = await db_client.post("/activities/", json=payload)
    assert created_response.status_code == 201

    created_activity = created_response.json()
    assert created_activity["name"] == name
    activity_id = UUID(created_activity["id"])

    get_response = await db_client.get(f"/activities/{activity_id}")
    assert get_response.status_code == 200
    retrieved_activity = get_response.json()

    assert created_activity["name"] == retrieved_activity["name"]
    assert created_activity["id"] == retrieved_activity["id"]


async def test_create_activity_already_exist(db_client):
    name = f"Odrik-{uuid4()}"
    payload = {"name": name}
    response = await db_client.post("/activities/", json=payload)
    assert response.status_code == 201
    created_activity = response.json()
    activity_id = UUID(created_activity["id"])

    retry_response = await db_client.post("/activities/", json=payload)
    assert retry_response.status_code == 409
    retry_activity = retry_response.json()
    assert retry_activity["detail"] == "Activity already exists"

    get_activity = await db_client.get("/activities/")
    assert  get_activity.status_code == 200
    activities = get_activity.json()

    matches = [activity for activity in activities if activity["name"] == payload["name"]]

    assert len(matches) == 1
    assert UUID(matches[0]["id"]) == activity_id


async def test_get_activity_not_found(db_client):
    activity_id = uuid4()
    response = await db_client.get(f"/activities/{activity_id}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Activity not found"