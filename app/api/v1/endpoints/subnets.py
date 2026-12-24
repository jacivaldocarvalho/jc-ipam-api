from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import SubnetStatus
from app.schemas import (
    SubnetCreate,
    SubnetList,
    SubnetRead,
    SubnetUpdate,
    SubnetUtilization,
)
from app.services import SubnetService

router = APIRouter(prefix="/subnets", tags=["Subnets"])


@router.post("", response_model=SubnetRead, status_code=status.HTTP_201_CREATED)
def create_subnet(data: SubnetCreate, db: Session = Depends(get_db)):  # noqa: B008
    return SubnetService(db).create(data)


@router.get("", response_model=SubnetList)
def list_subnets(
    ip_version: str | None = Query(default=None, pattern="^[46]$"),
    subnet_status: SubnetStatus | None = Query(default=None, alias="status"),  # noqa: B008
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),  # noqa: B008
):
    items, total = SubnetService(db).list(
        limit, offset, int(ip_version) if ip_version else None, subnet_status
    )
    return SubnetList(items=items, total=total, limit=limit, offset=offset)


@router.get("/{subnet_id}", response_model=SubnetRead)
def get_subnet(subnet_id: UUID, db: Session = Depends(get_db)):  # noqa: B008
    return SubnetService(db).get_by_id(subnet_id)


@router.get("/{subnet_id}/utilization", response_model=SubnetUtilization)
def subnet_utilization(subnet_id: UUID, db: Session = Depends(get_db)):  # noqa: B008
    return SubnetService(db).utilization(subnet_id)


@router.patch("/{subnet_id}", response_model=SubnetRead)
def update_subnet(  # noqa: B008
    subnet_id: UUID,
    data: SubnetUpdate,
    db: Session = Depends(get_db),  # noqa: B008
):
    return SubnetService(db).update(subnet_id, data)


@router.delete("/{subnet_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subnet(  # noqa: B008
    subnet_id: UUID,
    db: Session = Depends(get_db),  # noqa: B008
) -> Response:
    SubnetService(db).delete(subnet_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
