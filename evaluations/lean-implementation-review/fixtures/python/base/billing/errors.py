class AppError(Exception):
    status = 500
    code = "INTERNAL"


class NotFoundError(AppError):
    status = 404
    code = "NOT_FOUND"

    def __init__(self, what: str):
        super().__init__(f"{what} not found")


class UpstreamError(AppError):
    """A failed call to another service. `upstream_status` is 0 when no HTTP response arrived."""

    status = 502
    code = "UPSTREAM"

    def __init__(self, service: str, upstream_status: int):
        super().__init__(f"{service} responded {upstream_status}")
        self.service = service
        self.upstream_status = upstream_status
