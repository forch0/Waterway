"""MFA enforcement: privileged users without a TOTP device are confined
to enrolment endpoints until they enrol (PRD §11.1)."""

from .services import has_confirmed_totp, requires_mfa

_ALLOWED_PREFIXES = (
    "/api/v1/auth/mfa/",
    "/api/v1/auth/logout",
    "/api/v1/auth/me",
    "/api/v1/version",
    "/healthz",
    "/admin/",
)


class MFAEnforcementMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if (
            user is not None
            and user.is_authenticated
            and requires_mfa(user)
            and not has_confirmed_totp(user)
            and not request.path.startswith(_ALLOWED_PREFIXES)
        ):
            from django.http import JsonResponse

            return JsonResponse(
                {
                    "error": {
                        "code": "mfa_enrollment_required",
                        "message": "Multi-factor authentication must be enrolled "
                        "before continuing.",
                        "details": {},
                    }
                },
                status=403,
            )
        return self.get_response(request)
