from fastapi import APIRouter

from app.api.v1.endpoints.ip_addresses import router as ip_addresses_router
from app.api.v1.endpoints.subnets import router as subnets_router

api_router = APIRouter()
api_router.include_router(subnets_router)
api_router.include_router(ip_addresses_router)
