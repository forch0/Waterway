"""Uniform API error envelope: {"error": {code, message, details}}."""

from rest_framework.views import exception_handler


def waterway_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    code = getattr(exc, "default_code", "error")
    detail = exc.detail if hasattr(exc, "detail") else response.data

    if isinstance(detail, (list, tuple)) and detail:
        message = str(detail[0])
    elif isinstance(detail, dict):
        message = next(
            (str(v[0]) for v in detail.values() if isinstance(v, list) and v),
            "Request failed.",
        )
    else:
        message = str(detail)

    response.data = {
        "error": {
            "code": str(code),
            "message": message,
            "details": detail if isinstance(detail, dict) else {"detail": detail},
        }
    }
    return response
