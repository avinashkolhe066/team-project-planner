class ApiError(Exception):
    """Base class for errors raised by the API methods."""

    status = 400


class ValidationError(ApiError):
    """Invalid input, duplicate value or rule violation."""


class NotFound(ApiError):
    """A referenced resource does not exist."""

    status = 404
