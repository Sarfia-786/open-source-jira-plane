import { useEffect } from "react";
import { useTheme } from "next-themes";
import { observer } from "mobx-react-lite";
// hooks
import { useApplication, useEventTracker, useDashboard, useProject, useUser } from "hooks/store";
// components
import { TourRoot } from "components/onboarding";
import { UserGreetingsView } from "components/user";
import { IssuePeekOverview } from "components/issues";
import { WorkspaceHome } from "components/workspace-home";
import { DashboardWidgets } from "components/dashboard";
import { EmptyState, getEmptyStateImagePath } from "components/empty-state";
// ui
import { Spinner } from "@plane/ui";
// constants
import { EUserWorkspaceRoles } from "constants/workspace";
import { PRODUCT_TOUR_COMPLETED } from "constants/event-tracker";

export const WorkspaceDashboardView = observer(() => {
  // theme
  const { resolvedTheme } = useTheme();
  // store hooks
  const { captureEvent, setTrackElement } = useEventTracker();
  const {
    commandPalette: { toggleCreateProjectModal },
    router: { workspaceSlug },
  } = useApplication();
  const {
    currentUser,
    updateTourCompleted,
    membership: { currentWorkspaceRole },
  } = useUser();
  const { homeDashboardId, fetchHomeDashboardWidgets } = useDashboard();
  const { joinedProjectIds } = useProject();

  const isLightMode = resolvedTheme ? resolvedTheme === "light" : currentUser?.theme.theme === "light";
  const emptyStateImage = getEmptyStateImagePath("onboarding", "dashboard", isLightMode);

  const handleTourCompleted = () => {
    updateTourCompleted()
      .then(() => {
        captureEvent(PRODUCT_TOUR_COMPLETED, {
          user_id: currentUser?.id,
          state: "SUCCESS",
        });
      })
      .catch((error) => {
        console.error(error);
      });
  };

  // fetch home dashboard widgets on workspace change
  useEffect(() => {
    if (!workspaceSlug) return;

    fetchHomeDashboardWidgets(workspaceSlug);
  }, [fetchHomeDashboardWidgets, workspaceSlug]);

  const isEditingAllowed = currentWorkspaceRole === EUserWorkspaceRoles.ADMIN;

  if (!currentUser || !workspaceSlug) return <Spinner />;

  return (
    <>
      <IssuePeekOverview />
      <div className="h-full w-full overflow-y-auto bg-custom-background-90 p-4 md:p-7">
        {joinedProjectIds.length > 0 && !currentUser.is_tour_completed && (
          <div className="fixed left-0 top-0 z-20 grid h-full w-full place-items-center bg-custom-backdrop bg-opacity-50 transition-opacity">
            <TourRoot onComplete={handleTourCompleted} />
          </div>
        )}
        <WorkspaceHome
          key={`${workspaceSlug}:${currentUser.id}`}
          scope={{ slug: workspaceSlug, userId: currentUser.id }}
          greeting={<UserGreetingsView user={currentUser} />}
          overview={
            joinedProjectIds.length > 0 ? (
              homeDashboardId ? (
                <DashboardWidgets />
              ) : (
                <Spinner />
              )
            ) : (
              <EmptyState
                image={emptyStateImage}
                title="Start your first project"
                description="Join a project or create one to see your activity and metrics here."
                primaryButton={{
                  text: "Build your first project",
                  onClick: () => {
                    setTrackElement("Dashboard empty state");
                    toggleCreateProjectModal(true);
                  },
                }}
                size="lg"
                disabled={!isEditingAllowed}
              />
            )
          }
        />
      </div>
    </>
  );
});
