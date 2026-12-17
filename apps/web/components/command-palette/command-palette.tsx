import React, { useCallback, useEffect, FC } from "react";
import { useRouter } from "@plane/navigation";

import { observer } from "mobx-react-lite";
// hooks
import { useApplication, useEventTracker, useIssueDetail, useUser } from "hooks/store";
import useToast from "hooks/use-toast";
// components
import { CommandModal, ShortcutsModal } from "components/command-palette";
import { BulkDeleteIssuesModal } from "components/core";
import { CycleCreateUpdateModal } from "components/cycles";
import { CreateUpdateIssueModal, DeleteIssueModal } from "components/issues";
import { CreateUpdateModuleModal } from "components/modules";
import { CreateProjectModal } from "components/project";
import { CreateUpdateProjectViewModal } from "components/views";
import { CreateUpdatePageModal } from "components/pages";
// helpers
import { copyTextToClipboard } from "helpers/string.helper";
import { useCommandContext } from "./context";

export const CommandPalette: FC = observer(() => {
  const router = useRouter();
  const { workspaceSlug, projectId, issueId, cycleId, moduleId } = router.query;

  const {
    commandPalette,
    theme: { toggleSidebar },
  } = useApplication();
  const { setTrackElement } = useEventTracker();
  const { currentUser } = useUser();
  const detail = useIssueDetail();
  const { issue: issueDetails, project, canEdit, canCreateProject, canCreateIssue } = useCommandContext();
  const { removeIssue } = detail;

  const {
    toggleCommandPaletteModal,
    isCreateIssueModalOpen,
    toggleCreateIssueModal,
    isCreateCycleModalOpen,
    toggleCreateCycleModal,
    isCreatePageModalOpen,
    toggleCreatePageModal,
    isCreateProjectModalOpen,
    toggleCreateProjectModal,
    isCreateModuleModalOpen,
    toggleCreateModuleModal,
    isCreateViewModalOpen,
    toggleCreateViewModal,
    isShortcutModalOpen,
    toggleShortcutModal,
    isBulkDeleteIssueModalOpen,
    toggleBulkDeleteIssueModal,
    isDeleteIssueModalOpen,
    toggleDeleteIssueModal,
    isAnyModalOpen,
    createIssueStoreType,
  } = commandPalette;

  const { setToastAlert } = useToast();

  const copyIssueUrlToClipboard = useCallback(() => {
    if (!issueId) return;

    const url = new URL(window.location.href);
    copyTextToClipboard(url.href)
      .then(() => {
        setToastAlert({
          type: "success",
          title: "Copied to clipboard",
        });
      })
      .catch(() => {
        setToastAlert({
          type: "error",
          title: "Some error occurred",
        });
      });
  }, [setToastAlert, issueId]);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (!currentUser || !event.key || event.defaultPrevented || event.isComposing) return;
      const key = event.key.toLowerCase();
      const command = event.ctrlKey || event.metaKey;
      const target = event.target instanceof HTMLElement ? event.target : null;
      const opened = commandPalette.isCommandPaletteOpen;
      if (!opened && (isAnyModalOpen || detail.isAnyModalOpen || target?.closest('[role="dialog"]'))) return;

      // Capture before rich editors handle the same shortcut. Leave normal typing alone.
      if (command && key === "k" && !event.altKey && !event.shiftKey) {
        event.preventDefault();
        event.stopPropagation();
        if (!event.repeat) toggleCommandPaletteModal(!opened);
        return;
      }
      if (opened || target?.isContentEditable || target?.closest("input, textarea, select")) return;

      if (command) {
        if (key === "c" && event.altKey && issueId) {
          event.preventDefault();
          copyIssueUrlToClipboard();
        } else if (key === "b") {
          event.preventDefault();
          toggleSidebar();
        }
        return;
      }
      if (event.repeat || event.altKey) return;
      if (key === "c" && canCreateIssue) toggleCreateIssueModal(true);
      else if (key === "p" && canCreateProject) toggleCreateProjectModal(true);
      else if (key === "h") toggleShortcutModal(true);
      else if (key === "v" && canEdit && project?.issue_views_view) toggleCreateViewModal(true);
      else if (key === "d" && canEdit && project?.page_view) toggleCreatePageModal(true);
      else if (key === "q" && canEdit && project?.cycle_view) toggleCreateCycleModal(true);
      else if (key === "m" && canEdit && project?.module_view) toggleCreateModuleModal(true);
      else if ((key === "backspace" || key === "delete") && (project ? canEdit : canCreateProject)) {
        event.preventDefault();
        toggleBulkDeleteIssueModal(true);
      } else return;
      setTrackElement("Shortcut key");
    };
    document.addEventListener("keydown", handleKeyDown, true);
    return () => document.removeEventListener("keydown", handleKeyDown, true);
  }, [
    currentUser,
    commandPalette,
    detail,
    project,
    canEdit,
    canCreateProject,
    canCreateIssue,
    issueId,
    copyIssueUrlToClipboard,
    toggleCreateProjectModal,
    toggleCreateViewModal,
    toggleCreatePageModal,
    toggleShortcutModal,
    toggleCreateCycleModal,
    toggleCreateModuleModal,
    toggleBulkDeleteIssueModal,
    toggleCommandPaletteModal,
    toggleSidebar,
    toggleCreateIssueModal,
    isAnyModalOpen,
    setTrackElement,
  ]);

  const isDraftIssue = router?.asPath?.includes("draft-issues") || false;

  if (!currentUser) return null;

  return (
    <>
      <ShortcutsModal
        isOpen={isShortcutModalOpen}
        onClose={() => {
          toggleShortcutModal(false);
        }}
      />
      {workspaceSlug && (
        <CreateProjectModal
          isOpen={isCreateProjectModalOpen}
          onClose={() => {
            toggleCreateProjectModal(false);
          }}
          workspaceSlug={workspaceSlug.toString()}
        />
      )}
      {workspaceSlug && projectId && (
        <>
          <CycleCreateUpdateModal
            isOpen={isCreateCycleModalOpen}
            handleClose={() => toggleCreateCycleModal(false)}
            workspaceSlug={workspaceSlug.toString()}
            projectId={projectId.toString()}
          />
          <CreateUpdateModuleModal
            isOpen={isCreateModuleModalOpen}
            onClose={() => {
              toggleCreateModuleModal(false);
            }}
            workspaceSlug={workspaceSlug.toString()}
            projectId={projectId.toString()}
          />
          <CreateUpdateProjectViewModal
            isOpen={isCreateViewModalOpen}
            onClose={() => toggleCreateViewModal(false)}
            workspaceSlug={workspaceSlug.toString()}
            projectId={projectId.toString()}
          />
          <CreateUpdatePageModal
            isOpen={isCreatePageModalOpen}
            handleClose={() => toggleCreatePageModal(false)}
            projectId={projectId.toString()}
          />
        </>
      )}

      <CreateUpdateIssueModal
        isOpen={isCreateIssueModalOpen}
        onClose={() => toggleCreateIssueModal(false)}
        data={cycleId ? { cycle_id: cycleId.toString() } : moduleId ? { module_ids: [moduleId.toString()] } : undefined}
        storeType={createIssueStoreType}
        isDraft={isDraftIssue}
      />

      {workspaceSlug && projectId && issueId && issueDetails && (
        <DeleteIssueModal
          handleClose={() => toggleDeleteIssueModal(false)}
          isOpen={isDeleteIssueModalOpen}
          data={issueDetails}
          onSubmit={async () => {
            await removeIssue(workspaceSlug.toString(), projectId.toString(), issueId.toString());
            router.push(`/${workspaceSlug}/projects/${projectId}/issues`);
          }}
        />
      )}

      <BulkDeleteIssuesModal
        isOpen={isBulkDeleteIssueModalOpen}
        onClose={() => {
          toggleBulkDeleteIssueModal(false);
        }}
        user={currentUser}
      />
      {commandPalette.isCommandPaletteOpen && <CommandModal key={router.asPath} />}
    </>
  );
});
