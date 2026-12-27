from django.urls import path

from .views import (
    ConfirmView,
    InvitationAcceptView,
    LoginView,
    LogoutView,
    MembershipDetailView,
    MembershipListView,
    MeView,
    MFADisableView,
    MFAEnrollView,
    MFAVerifyView,
    PlatformUserListView,
    TerminalAssignmentView,
)

urlpatterns = [
    path("auth/login", LoginView.as_view()),
    path("auth/logout", LogoutView.as_view()),
    path("auth/me", MeView.as_view()),
    path("auth/confirm", ConfirmView.as_view()),
    path("auth/mfa/enroll", MFAEnrollView.as_view()),
    path("auth/mfa/verify", MFAVerifyView.as_view()),
    path("auth/mfa/disable", MFADisableView.as_view()),
    path(
        "operators/<uuid:operator_id>/memberships",
        MembershipListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/memberships/<uuid:pk>",
        MembershipDetailView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/memberships/<uuid:pk>/assignments",
        TerminalAssignmentView.as_view(),
    ),
    path("invitations/<str:token>/accept", InvitationAcceptView.as_view()),
    path("platform/users", PlatformUserListView.as_view()),
]
