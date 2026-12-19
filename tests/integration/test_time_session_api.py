from uuid import uuid4



async def test_session_lifecycle(db_client):
    name = f"Odrik-{uuid4()}"
    payload = {"name": name}
    comment = "Mr Byba"

    response = await db_client.post("/activities/", json=payload)
    assert response.status_code == 201

    activity_id = response.json()["id"]
    response = await db_client.post("/sessions/start", json={"activity_id": activity_id})
    assert response.status_code == 201
    assert response.json()["ended_at"] is None
    session_id = response.json()["id"]

    response = await db_client.post(f"/sessions/{session_id}/stop")
    assert response.status_code == 200
    duration_seconds = response.json()["duration_seconds"]
    assert response.json()["ended_at"] is not None
    assert isinstance(duration_seconds, int)
    assert duration_seconds >= 0

    response = await db_client.patch(f"/sessions/{session_id}/comment", json={"comment": comment})
    assert response.status_code == 200

    response = await db_client.get(f"/sessions/{session_id}")
    assert response.status_code == 200
    assert response.json()["comment"] == comment


async def test_start_another_session(db_client):
    response = await db_client.post("/activities/", json={"name": f"Odrik-{uuid4()}"})
    assert response.status_code == 201
    activity_id = response.json()["id"]

    response = await db_client.post("/sessions/start", json={"activity_id": activity_id})
    assert response.status_code == 201
    session_id = response.json()["id"]

    response = await db_client.post("/activities/", json={"name": f"Odrik-{uuid4()}"})
    assert response.status_code == 201
    another_activity = response.json()["id"]

    response = await db_client.post("/sessions/start", json={"activity_id": another_activity})
    assert response.status_code == 409

    response = await db_client.get("/sessions/", params={"is_active": True})
    assert response.status_code == 200
    sessions = response.json()

    matches = [session for session in sessions if session["id"] == session_id]

    assert len(sessions) == 1
    assert matches[0]["activity_id"] == activity_id


async def test_start_session_activity_not_found(db_client):
    response = await db_client.get("/sessions/")
    assert response.status_code == 200
    before_ids = {session["id"] for session in response.json()}

    activity_id = str(uuid4())
    response = await db_client.post("/sessions/start", json={"activity_id": activity_id})
    assert response.status_code == 404
    assert response.json()["detail"] == "Activity not found"

    response = await db_client.get("/sessions/")
    assert response.status_code == 200
    after_ids = {session["id"] for session in response.json()}

    assert before_ids == after_ids


async def test_combined_session_filtering(db_client):
    activity_ids = []

    for _ in range(2):
        response = await db_client.post("/activities/", json={"name": f"Odrik-{uuid4()}"})
        assert response.status_code == 201
        activity_ids.append(response.json()["id"])

    response = await db_client.post("/sessions/start", json={"activity_id": activity_ids[0]})
    assert response.status_code == 201
    expected_session_id = response.json()["id"]
    response = await db_client.post(f"/sessions/{expected_session_id}/stop")
    assert response.status_code == 200

    response = await db_client.post("/sessions/start", json={"activity_id": activity_ids[1]})
    assert response.status_code == 201
    other_session_id = response.json()["id"]
    response = await db_client.post(f"/sessions/{other_session_id}/stop")
    assert response.status_code == 200

    response = await db_client.post("/sessions/start", json={"activity_id": activity_ids[0]})
    assert response.status_code == 201

    response = await db_client.get("/sessions/", params={"activity_id": activity_ids[0], "is_active": False})
    assert response.status_code == 200
    sessions = response.json()
    assert len(sessions) == 1
    assert sessions[0]["id"] == expected_session_id