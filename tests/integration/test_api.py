from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "SAMEORIGIN"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_error_responses_have_security_headers_and_sanitized_envelopes():
    response = client.get("/nonexistent")
    assert response.status_code == 404
    for header, value in {
        "x-content-type-options": "nosniff",
        "x-frame-options": "SAMEORIGIN",
        "referrer-policy": "no-referrer",
    }.items():
        assert response.headers[header] == value
    assert response.json()["error"]["details"] == []


def test_unexpected_and_unavailable_errors_have_security_headers(monkeypatch):
    from app.api import exception_handlers
    from app.main import create_app

    application = create_app()

    @application.get("/unexpected")
    def unexpected():
        raise RuntimeError("private detail")

    @application.get("/unavailable")
    def unavailable():
        raise exception_handlers.OperationalError("SELECT", {}, Exception("private"))

    error_client = TestClient(application, raise_server_exceptions=False)
    for path, status_code in [("/unexpected", 500), ("/unavailable", 503)]:
        response = error_client.get(path)
        assert response.status_code == status_code
        assert response.json()["error"]["details"] == []
        assert "private" not in response.text
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "SAMEORIGIN"
        assert response.headers["referrer-policy"] == "no-referrer"


def test_swagger_docs() -> None:
    response = client.get("/docs")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Swagger UI" in response.text


def test_redoc() -> None:
    response = client.get("/redoc")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "ReDoc" in response.text


def test_openapi_schema() -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200

    schema = response.json()

    assert schema["openapi"] == "3.1.0"
    assert schema["info"]["title"] == "JC IPAM API"
    assert schema["info"]["version"] == "0.1.0"
    assert "/health" in schema["paths"]
    assert "get" in schema["paths"]["/health"]


def test_not_found() -> None:
    response = client.get("/nonexistent")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "NOT_FOUND", "message": "Not Found", "details": []}
    }


def test_method_not_allowed() -> None:
    response = client.post("/health")

    assert response.status_code == 405
    assert response.json() == {
        "error": {
            "code": "METHOD_NOT_ALLOWED",
            "message": "Method Not Allowed",
            "details": [],
        }
    }
    assert "GET" in response.headers["allow"]


def test_openapi_documents_error_response_contracts():
    schema = client.get("/openapi.json").json()
    for _path, methods in schema["paths"].items():
        for operation in methods.values():
            if not isinstance(operation, dict) or "responses" not in operation:
                continue
            responses = operation["responses"]
            for status_code in ("404", "409", "422", "500", "503"):
                if status_code in responses:
                    assert responses[status_code]["content"]["application/json"][
                        "schema"
                    ]["$ref"].endswith("/ErrorResponse")
