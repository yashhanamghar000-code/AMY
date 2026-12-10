import logging

from fastapi import Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class AMYException(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: dict | None = None,
    ):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}

        super().__init__(message)


class AgentError(AMYException):
    pass


class TaskError(AMYException):
    pass


class ProviderError(AMYException):
    pass


class AuthenticationError(AMYException):
    pass


class AuthorizationError(AMYException):
    pass


class ValidationError(AMYException):
    pass


class RateLimitError(AMYException):
    pass


class PublishingError(AMYException):
    pass


class SchedulingError(AMYException):
    pass


class TaskCancelledError(AMYException):
    pass


def not_found(what: str = "Resource") -> AMYException:
    return AMYException("NOT_FOUND", f"{what} not found.", 404)


def conflict(message: str, code: str = "CONFLICT") -> AMYException:
    return AMYException(code, message, 409)


def bad_request(message: str, code: str = "BAD_REQUEST") -> AMYException:
    return AMYException(code, message, 400)


def unauthorized(message: str = "Please sign in.") -> AuthenticationError:
    return AuthenticationError("UNAUTHENTICATED", message, 401)


def forbidden(message: str = "You do not have permission to do this.") -> AuthorizationError:
    return AuthorizationError("FORBIDDEN", message, 403)


class UsageLimitError(AMYException):
    def __init__(self, metric: str, limit: int, plan: str, message: str | None = None) -> None:
        super().__init__(
            "USAGE_LIMIT_REACHED",
            message
            or f"Your {plan} plan allows {limit} {metric.replace('_', ' ')} per month. "
            "Upgrade the plan to continue.",
            402,
            {"metric": metric, "limit": limit, "plan": plan},
        )


async def amy_exception_handler(
    request: Request,
    exc: AMYException,
):
    logger.log(
        logging.ERROR if exc.status_code >= 500 else logging.INFO,
        "AMY exception: %s - %s",
        exc.code,
        exc.message,
    )

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        },
    )


async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
):
    logger.exception(
        "Unhandled exception",
        exc_info=exc,
    )

    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected server error occurred.",
                "details": {},
            },
        },
    )