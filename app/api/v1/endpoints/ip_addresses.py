from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import IPAddressStatus
from app.schemas import IPAddressCreate, IPAddressList, IPAddressRead, IPAddressUpdate
from app.services import IPAddressService

router = APIRouter(prefix="/ip-addresses", tags=["IP addresses"])


@router.post("", response_model=IPAddressRead, status_code=status.HTTP_201_CREATED)
def create_ip_address(  # noqa: B008
    data: IPAddressCreate,
    db: Session = Depends(get_db),  # noqa: B008
):
    return IPAddressService(db).create(data)


@router.get("", response_model=IPAddressList)
def list_ip_addresses(
    subnet_id: UUID | None = None,
    address_status: IPAddressStatus | None = Query(default=None, alias="status"),  # noqa: B008
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),  # noqa: B008
):
    items, total = IPAddressService(db).list(limit, offset, subnet_id, address_status)
    return IPAddressList(items=items, total=total, limit=limit, offset=offset)


@router.get("/{address_id}", response_model=IPAddressRead)
def get_ip_address(  # noqa: B008
    address_id: UUID,
    db: Session = Depends(get_db),  # noqa: B008
):
    return IPAddressService(db).get_by_id(address_id)


@router.patch("/{address_id}", response_model=IPAddressRead)
def update_ip_address(
    address_id: UUID,
    data: IPAddressUpdate,
    db: Session = Depends(get_db),  # noqa: B008
):
    return IPAddressService(db).update(address_id, data)


@router.delete("/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ip_address(  # noqa: B008
    address_id: UUID,
    db: Session = Depends(get_db),  # noqa: B008
) -> Response:
    IPAddressService(db).delete(address_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
