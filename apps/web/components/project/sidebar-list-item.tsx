import { useRef, useState } from "react";
import { Link } from "react-router";
import { useRouter } from "@plane/navigation";
import { DraggableProvided, DraggableStateSnapshot } from "@hello-pangea/dnd";
import { observer } from "mobx-react-lite";
// icons
import { MoreVertical, PenSquare, LinkIcon, Star, Settings, Share2, LogOut, MoreHorizontal } from "lucide-react";
// hooks
import { useApplication, useEventTracker, useProject } from "hooks/store";
import useOutsideClickDetector from "hooks/use-outside-click-detector";
import useToast from "hooks/use-toast";
// helpers
import { renderEmoji } from "helpers/emoji.helper";
// components
import { CustomMenu, Tooltip, ArchiveIcon } from "@plane/ui";
import { LeaveProjectModal, PublishProjectModal } from "components/project";
import { EUserProjectRoles } from "constants/project";

type Props = {
  projectId: string;
  provided?: DraggableProvided;
  snapshot?: DraggableStateSnapshot;
  handleCopyText: () => void;
};

export const ProjectSidebarListItem: React.FC<Props> = observer((props) => {
  const { projectId, provided, snapshot, handleCopyText } = props;
  // store hooks
  const { theme: themeStore } = useApplication();
  const { setTrackElement } = useEventTracker();
  const { addProjectToFavorites, removeProjectFromFavorites, getProjectById } = useProject();
  // states
  const [leaveProjectModalOpen, setLeaveProjectModal] = useState(false);
  const [publishModalOpen, setPublishModal] = useState(false);
  const [isMenuActive, setIsMenuActive] = useState(false);
  // router
  const router = useRouter();
  const { workspaceSlug, projectId: URLProjectId } = router.query;
  // toast alert
  const { setToastAlert } = useToast();
  // derived values
  const project = getProjectById(projectId);

  const isAdmin = project?.member_role === EUserProjectRoles.ADMIN;
  const isViewerOrGuest =
    project?.member_role && [EUserProjectRoles.VIEWER, EUserProjectRoles.GUEST].includes(project.member_role);

  const isCollapsed = themeStore.sidebarCollapsed;

  const actionSectionRef = useRef<HTMLDivElement | null>(null);

  const handleAddToFavorites = () => {
    if (!workspaceSlug || !project) return;

    addProjectToFavorites(workspaceSlug.toString(), project.id).catch(() => {
      setToastAlert({
        type: "error",
        title: "Error!",
        message: "Couldn't add the project to favorites. Please try again.",
      });
    });
  };

  const handleRemoveFromFavorites = () => {
    if (!workspaceSlug || !project) return;

    removeProjectFromFavorites(workspaceSlug.toString(), project.id).catch(() => {
      setToastAlert({
        type: "error",
        title: "Error!",
        message: "Couldn't remove the project from favorites. Please try again.",
      });
    });
  };

  const handleLeaveProject = () => {
    setTrackElement("APP_SIDEBAR_PROJECT_DROPDOWN");
    setLeaveProjectModal(true);
  };

  const handleLeaveProjectModalClose = () => {
    setLeaveProjectModal(false);
  };

  const handleProjectClick = () => {
    if (themeStore.isMobileSidebar) {
      themeStore.toggleSidebar(true);
    }
  };

  useOutsideClickDetector(actionSectionRef, () => setIsMenuActive(false));

  if (!project) return null;

  return (
    <>
      <PublishProjectModal isOpen={publishModalOpen} project={project} onClose={() => setPublishModal(false)} />
      <LeaveProjectModal project={project} isOpen={leaveProjectModalOpen} onClose={handleLeaveProjectModalClose} />
      <div
        className={`group relative flex w-full items-center rounded-md px-2 py-1 hover:bg-custom-sidebar-background-80 ${
          URLProjectId === project.id
            ? "bg-custom-primary-100/10 text-custom-primary-100"
            : "text-custom-sidebar-text-200"
        } ${snapshot?.isDragging ? "opacity-60" : ""} ${isMenuActive ? "!bg-custom-sidebar-background-80" : ""}`}
      >
        {provided && (
          <Tooltip
            tooltipContent={project.sort_order === null ? "Join the project to rearrange" : "Drag to rearrange"}
            position="top-right"
          >
            <button
              type="button"
              className={`absolute -left-2.5 top-1/2 hidden -translate-y-1/2 rounded p-0.5 text-custom-sidebar-text-400 ${
                isCollapsed ? "" : "group-hover:!flex"
              } ${project.sort_order === null ? "cursor-not-allowed opacity-60" : ""} ${isMenuActive ? "!flex" : ""}`}
              {...provided?.dragHandleProps}
            >
              <MoreVertical className="h-3.5" />
              <MoreVertical className="-ml-5 h-3.5" />
            </button>
          </Tooltip>
        )}
        <Tooltip tooltipContent={`${project.name}`} position="right" className="ml-2" disabled={!isCollapsed}>
          <Link
            to={`/${workspaceSlug}/projects/${project.id}/issues`}
            aria-label={project.name}
            aria-current={URLProjectId === project.id ? "location" : undefined}
            onClick={handleProjectClick}
            className={`flex min-w-0 flex-1 items-center gap-2 rounded text-sm font-medium focus-visible:ring-2 focus-visible:ring-custom-primary-100 ${
              isCollapsed ? "justify-center" : ""
            }`}
          >
            {project.emoji ? (
              <span className="grid h-7 w-7 flex-shrink-0 place-items-center rounded uppercase">
                {renderEmoji(project.emoji)}
              </span>
            ) : project.icon_prop ? (
              <div className="grid h-7 w-7 flex-shrink-0 place-items-center">{renderEmoji(project.icon_prop)}</div>
            ) : (
              <span className="grid h-7 w-7 flex-shrink-0 place-items-center rounded bg-gray-700 uppercase text-white">
                {project?.name.charAt(0)}
              </span>
            )}

            {!isCollapsed && <span className="truncate">{project.name}</span>}
          </Link>
        </Tooltip>

        {!isCollapsed && (
          <CustomMenu
            customButton={
              <div
                ref={actionSectionRef}
                className="my-auto mt-1.5 w-full cursor-pointer px-1 text-custom-sidebar-text-400 duration-300"
                onClick={() => setIsMenuActive(!isMenuActive)}
              >
                <span className="sr-only">{project.name} actions</span>
                <MoreHorizontal className="h-3.5 w-3.5" />
              </div>
            }
            className={`flex-shrink-0 md:opacity-0 md:group-hover:opacity-100 md:group-focus-within:opacity-100 ${
              isMenuActive ? "!opacity-100" : ""
            }`}
            buttonClassName="!text-custom-sidebar-text-400"
            ellipsis
            placement="bottom-start"
          >
            {!project.is_favorite && (
              <CustomMenu.MenuItem onClick={handleAddToFavorites}>
                <span className="flex items-center justify-start gap-2">
                  <Star className="h-3.5 w-3.5 stroke-[1.5]" />
                  <span>Add to favorites</span>
                </span>
              </CustomMenu.MenuItem>
            )}
            {project.is_favorite && (
              <CustomMenu.MenuItem onClick={handleRemoveFromFavorites}>
                <span className="flex items-center justify-start gap-2">
                  <Star className="h-3.5 w-3.5 fill-orange-400 stroke-[1.5] text-orange-400" />
                  <span>Remove from favorites</span>
                </span>
              </CustomMenu.MenuItem>
            )}
            <CustomMenu.MenuItem onClick={handleCopyText}>
              <span className="flex items-center justify-start gap-2">
                <LinkIcon className="h-3.5 w-3.5 stroke-[1.5]" />
                <span>Copy project link</span>
              </span>
            </CustomMenu.MenuItem>

            {/* publish project settings */}
            {isAdmin && (
              <CustomMenu.MenuItem onClick={() => setPublishModal(true)}>
                <div className="relative flex flex-shrink-0 items-center justify-start gap-2">
                  <div className="flex h-4 w-4 cursor-pointer items-center justify-center rounded text-custom-sidebar-text-200 transition-all duration-300 hover:bg-custom-sidebar-background-80">
                    <Share2 className="h-3.5 w-3.5 stroke-[1.5]" />
                  </div>
                  <div>{project.is_deployed ? "Publish settings" : "Publish"}</div>
                </div>
              </CustomMenu.MenuItem>
            )}

            {project.archive_in > 0 && (
              <CustomMenu.MenuItem>
                <Link to={`/${workspaceSlug}/projects/${project?.id}/archived-issues/`}>
                  <div className="flex items-center justify-start gap-2">
                    <ArchiveIcon className="h-3.5 w-3.5 stroke-[1.5]" />
                    <span>Archived Issues</span>
                  </div>
                </Link>
              </CustomMenu.MenuItem>
            )}
            <CustomMenu.MenuItem>
              <Link to={`/${workspaceSlug}/projects/${project?.id}/draft-issues/`}>
                <div className="flex items-center justify-start gap-2">
                  <PenSquare className="h-3.5 w-3.5 stroke-[1.5] text-custom-text-300" />
                  <span>Draft Issues</span>
                </div>
              </Link>
            </CustomMenu.MenuItem>
            {!isViewerOrGuest && (
              <CustomMenu.MenuItem>
                <Link to={`/${workspaceSlug}/projects/${project.id}/settings`}>
                  <div className="flex items-center justify-start gap-2">
                    <Settings className="h-3.5 w-3.5 stroke-[1.5]" />
                    <span>Settings</span>
                  </div>
                </Link>
              </CustomMenu.MenuItem>
            )}
            {/* leave project */}
            {isViewerOrGuest && (
              <CustomMenu.MenuItem onClick={handleLeaveProject}>
                <div className="flex items-center justify-start gap-2">
                  <LogOut className="h-3.5 w-3.5 stroke-[1.5]" />
                  <span>Leave project</span>
                </div>
              </CustomMenu.MenuItem>
            )}
          </CustomMenu>
        )}
      </div>
    </>
  );
});
