import { useRouter } from "@plane/navigation";
import { useIssueDetail, useProject, useUser } from "hooks/store";
import { EUserProjectRoles } from "constants/project";
import { EUserWorkspaceRoles } from "constants/workspace";

// Read the same MobX objects as the detail views, including optimistic edits.
// Query parameters alone must not turn a list page into a detail action target.
export const useCommandContext = () => {
  const router = useRouter();
  const { workspaceSlug, projectId, issueId, pageId } = router.query;
  const { membership, currentUser } = useUser();
  const { getProjectById } = useProject();
  const { peekIssue, issue: issueStore } = useIssueDetail();
  const workspace = typeof workspaceSlug === "string" ? workspaceSlug : "";
  const id = typeof projectId === "string" && router.pathname.includes("/projects/[projectId]") ? projectId : "";
  const project = id && membership.hasPermissionToProject[id] ? getProjectById(id) : null;
  const role = project ? membership.projectMemberInfo[id]?.role ?? 0 : 0;
  const canEdit = role >= EUserProjectRoles.MEMBER;
  const canCreateProject = !!workspace && (membership.currentWorkspaceRole ?? 0) >= EUserWorkspaceRoles.MEMBER;
  const peek = peekIssue?.workspaceSlug === workspace && peekIssue.projectId === id ? peekIssue : undefined;
  const detailId = router.pathname.endsWith("/issues/[issueId]") && typeof issueId === "string" ? issueId : "";
  const target = peek?.issueId ?? detailId;
  const record = project && target ? issueStore.getIssueById(target) : undefined;
  const issue = record?.project_id === id ? record : undefined;
  const page =
    !peek && project?.page_view && router.pathname.endsWith("/pages/[pageId]") && typeof pageId === "string"
      ? pageId
      : "";
  return {
    workspace,
    project,
    role,
    canEdit,
    canCreateProject,
    canCreateIssue: id ? canEdit : canCreateProject,
    issue,
    page,
    peek,
    currentUser,
    membership,
  };
};

export type CommandContext = ReturnType<typeof useCommandContext>;
