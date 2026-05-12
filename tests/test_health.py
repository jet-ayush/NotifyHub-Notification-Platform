from fastapi.testclient import TestClient

from app.main import app


def test_health_check() -> None:
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_get_notification() -> None:
    client = TestClient(app)

    create_response = client.post(
        "/notifications",
        json={
            "channel": "email",
            "recipient": "user@example.com",
            "subject": "Welcome",
            "body": "Thanks for signing up.",
        },
    )

    assert create_response.status_code == 201
    notification = create_response.json()
    assert notification["channel"] == "email"
    assert notification["recipient"] == "user@example.com"
    assert notification["status"] == "accepted"

    get_response = client.get(f"/notifications/{notification['id']}")

    assert get_response.status_code == 200
    assert get_response.json()["id"] == notification["id"]


def test_get_unknown_notification_returns_404() -> None:
    client = TestClient(app)

    response = client.get("/notifications/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404
