from fastapi import APIRouter

from app.api.v1.endpoints.ip_addresses import router as ip_addresses_router
from app.api.v1.endpoints.subnets import router as subnets_router
from app.schemas.error import ErrorResponse

api_router = APIRouter(
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    }
)
api_router.include_router(subnets_router)
api_router.include_router(ip_addresses_router)
