from django.db import transaction
from django.utils import timezone
from rest_framework import exceptions

from plane.db.models import (
    ProjectMember,
    ProjectMemberInvite,
    WorkspaceMember,
    WorkspaceMemberInvite,
)
from plane.db.models.workspace import WorkspaceRole


def invitations(email):
    return tuple(
        model.objects.filter(email=email).exclude(
            accepted=False, responded_at__isnull=False
        )
        for model in (WorkspaceMemberInvite, ProjectMemberInvite)
    )


def verified_invitation(request, email):
    # The emailed UUID must have been accepted in this browser. Only verified
    # accounts can obtain invitation IDs through the in-app inbox.
    invite_id = request.session.get("signup_invitation")
    return bool(invite_id) and any(
        invites.filter(pk=invite_id, accepted=True).exists()
        for invites in invitations(email)
    )


def respond_to_invitation(request, invite):
    if invite.email != request.data.get("email"):
        raise exceptions.PermissionDenied(
            {"error": "Invitation email does not match."}
        )
    accepted = request.data.get("accepted")
    if not isinstance(accepted, bool):
        raise exceptions.ValidationError(
            {"error": "An invitation response is required."}
        )
    if invite.responded_at and not (accepted and invite.accepted):
        raise exceptions.ValidationError(
            {"error": "This invitation was already answered."}
        )
    invite.accepted = accepted
    invite.responded_at = timezone.now()
    invite.save(update_fields=["accepted", "responded_at"])
    if accepted:
        if (
            request.user.is_authenticated
            and request.user.email == invite.email
        ):
            request.user.is_email_verified = True
            request.user.save(update_fields=["is_email_verified"])
            apply_invitations(request.user)
        else:
            # Grant access only after authentication as the invited account.
            request.session["signup_invitation"] = str(invite.pk)
    return accepted


def grant_workspace(invite, user):
    membership, created = WorkspaceMember.objects.get_or_create(
        workspace_id=invite.workspace_id,
        member=user,
        defaults={"role": invite.role},
    )
    if not created and not membership.is_active:
        membership.role = invite.role
        membership.is_active = True
        membership.save(update_fields=["is_active", "role"])
    invite.delete()


@transaction.atomic
def apply_invitations(user):
    workspace, project = invitations(user.email)
    for invite in workspace.select_for_update().filter(accepted=True):
        grant_workspace(invite, user)
    for invite in project.select_for_update().filter(accepted=True):
        # A project invite cannot grant workspace admin or undo a removal.
        membership, _ = WorkspaceMember.objects.get_or_create(
            workspace_id=invite.workspace_id,
            member=user,
            defaults={"role": min(invite.role, WorkspaceRole.MEMBER)},
        )
        if membership.is_active:
            grant, created = ProjectMember.objects.get_or_create(
                project_id=invite.project_id,
                member=user,
                defaults={"role": invite.role},
            )
            if not created and not grant.is_active:
                grant.role = invite.role
                grant.is_active = True
                grant.save(update_fields=["role", "is_active"])
        invite.delete()
