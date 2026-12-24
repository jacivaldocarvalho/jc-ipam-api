class DomainError(Exception):
    code = "DOMAIN_ERROR"

    def __init__(self, message: str = "Domain error", *, code: str | None = None):
        super().__init__(message)
        if code is not None:
            self.code = code


class NotFoundError(DomainError):
    code = "RESOURCE_NOT_FOUND"


class ConflictError(DomainError):
    code = "RESOURCE_CONFLICT"


class ValidationError(DomainError):
    code = "IPAM_VALIDATION_ERROR"
