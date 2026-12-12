from django.db import transaction
from rest_framework import exceptions

from plane.db.models import (
    ProjectMember,
    ProjectMemberInvite,
    WorkspaceMember,
    WorkspaceMemberInvite,
)


def invitations(email):
    return (
        WorkspaceMemberInvite.objects.filter(email=email).exclude(
            accepted=False, responded_at__isnull=False
        ),
        ProjectMemberInvite.objects.filter(email=email).exclude(
            accepted=False, responded_at__isnull=False
        ),
    )


def verified_invitation(request, email):
    # An email address alone isn't proof of possession of an invitation.
    pending = invitations(email)
    if not any(invites.exists() for invites in pending):
        return False
    invitation = request.session.get("signup_invitation")
    if invitation and any(
        invites.filter(pk=invitation, accepted=True).exists()
        for invites in pending
    ):
        return True
    raise exceptions.PermissionDenied(
        {
            "error": "Open and accept the invitation from your email in this browser first."
        }
    )


@transaction.atomic
def apply_invitations(user):
    workspace, project = invitations(user.email)
    for invite in workspace.select_for_update().filter(accepted=True):
        WorkspaceMember.objects.get_or_create(
            workspace_id=invite.workspace_id,
            member=user,
            defaults={"role": invite.role},
        )
        invite.delete()
    for invite in project.select_for_update().filter(accepted=True):
        # A project admin invitation cannot confer workspace administration.
        WorkspaceMember.objects.get_or_create(
            workspace_id=invite.workspace_id,
            member=user,
            defaults={"role": min(invite.role, 15)},
        )
        ProjectMember.objects.get_or_create(
            project_id=invite.project_id,
            member=user,
            defaults={"role": invite.role},
        )
        invite.delete()
