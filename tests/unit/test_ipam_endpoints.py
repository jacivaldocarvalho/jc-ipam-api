from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.api.exception_handlers import register_exception_handlers
from app.api.v1.endpoints import ip_addresses, subnets
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import IPAddress, Subnet


def _app():
    application = FastAPI()
    register_exception_handlers(application)
    return application


@pytest.mark.parametrize(
    ("module", "prefix", "entity"),
    [(subnets, "subnet", Subnet), (ip_addresses, "address", IPAddress)],
)
def test_endpoint_functions_delegate_crud(monkeypatch, module, prefix, entity):
    service = Mock()
    item = entity()
    service.create.return_value = item
    service.get_by_id.return_value = item
    service.update.return_value = item
    service.list.return_value = ([], 0)
    service.utilization.return_value = Mock()
    monkeypatch.setattr(
        module,
        "SubnetService" if prefix == "subnet" else "IPAddressService",
        lambda db: service,
    )
    identifier = uuid4()
    if prefix == "subnet":
        listed = module.list_subnets(
            ip_version=4, subnet_status=None, limit=20, offset=0, db=Mock()
        )
        utilization = module.subnet_utilization(identifier, Mock())
        created = module.create_subnet(Mock(), Mock())
        read = module.get_subnet(identifier, Mock())
        updated = module.update_subnet(identifier, Mock(), Mock())
        deleted = module.delete_subnet(identifier, Mock())
    else:
        listed = module.list_ip_addresses(
            subnet_id=None, address_status=None, limit=20, offset=0, db=Mock()
        )
        created = module.create_ip_address(Mock(), Mock())
        read = module.get_ip_address(identifier, Mock())
        updated = module.update_ip_address(identifier, Mock(), Mock())
        deleted = module.delete_ip_address(identifier, Mock())
    assert listed.items == []
    if prefix == "subnet":
        assert utilization is service.utilization.return_value
    assert created is item and read is item and updated is item
    assert deleted.status_code == 204 and deleted.body == b""


@pytest.mark.parametrize(
    ("error", "code", "detail"),
    [
        (NotFoundError(), 404, "Resource not found"),
        (ConflictError(), 409, "Resource conflict"),
        (ValidationError(), 422, "Validation failed"),
    ],
)
def test_domain_exception_handlers(error, code, detail):
    application = _app()

    @application.get("/")
    def failing():
        raise error

    response = TestClient(application).get("/")
    assert response.status_code == code
    expected_code = {
        404: "RESOURCE_NOT_FOUND",
        409: "RESOURCE_CONFLICT",
        422: "IPAM_VALIDATION_ERROR",
    }[code]
    assert response.json() == {
        "error": {"code": expected_code, "message": detail, "details": []}
    }


@pytest.mark.parametrize(
    ("error", "status", "code", "message"),
    [
        (
            OperationalError("SELECT 1", {}, Exception("secret")),
            503,
            "SERVICE_UNAVAILABLE",
            "Database unavailable",
        ),
        (
            SQLAlchemyError("secret SQL"),
            500,
            "INTERNAL_SERVER_ERROR",
            "Internal server error",
        ),
        (
            RuntimeError("secret detail"),
            500,
            "INTERNAL_SERVER_ERROR",
            "Internal server error",
        ),
    ],
)
def test_exception_handlers_return_sanitized_envelopes(error, status, code, message):
    application = _app()

    @application.get("/")
    def failing():
        raise error

    response = TestClient(application, raise_server_exceptions=False).get("/")
    assert response.status_code == status
    assert response.json() == {
        "error": {"code": code, "message": message, "details": []}
    }
    assert "secret" not in response.text


def test_request_validation_envelope_is_sanitized():
    application = _app()

    @application.get("/")
    def endpoint(value: int):
        return value

    response = TestClient(application).get("/?value=invalid")
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["message"] == "Invalid request value"
