import { useEffect } from "react";

import { Link } from "react-router";
import { setQueryParam, useRouter } from "@plane/navigation";

// mobx
import { observer } from "mobx-react-lite";
// components
// import { NavbarSearch } from "./search";
import { NavbarIssueBoardView } from "./issue-board-view";
import { NavbarTheme } from "./theme";
import { IssueFiltersDropdown } from "components/issues/filters";
// ui
import { Avatar, Button } from "@plane/ui";
import { Briefcase } from "lucide-react";
// lib
import { useMobxStore } from "lib/mobx/store-provider";
// store
import { RootStore } from "store/root";
import { TIssueBoardKeys } from "types/issue";

const renderEmoji = (emoji: string | { name: string; color: string }) => {
  if (!emoji) return;

  if (typeof emoji === "object")
    return (
      <span style={{ color: emoji.color }} className="material-symbols-rounded text-lg">
        {emoji.name}
      </span>
    );
  else return isNaN(parseInt(emoji)) ? emoji : String.fromCodePoint(parseInt(emoji));
};

const IssueNavbar = observer(() => {
  const {
    project: projectStore,
    user: userStore,
    issuesFilter: { updateFilters },
  }: RootStore = useMobxStore();
  // router
  const router = useRouter();
  const { project_slug, board } = router.query;
  const labels = router.query.labels?.toString();
  const states = router.query.states?.toString();
  const priorities = router.query.priorities?.toString();
  const user = userStore.currentUser;
  const views = projectStore.deploySettings?.views;

  useEffect(() => {
    if (typeof project_slug !== "string") return;
    updateFilters(project_slug, {
      priority: priorities?.split(",").filter(Boolean) ?? [],
      state: states?.split(",").filter(Boolean) ?? [],
      labels: labels?.split(",").filter(Boolean) ?? [],
    });
  }, [project_slug, labels, states, priorities, updateFilters]);

  useEffect(() => {
    if (!views) return;
    const boards: TIssueBoardKeys[] = ["list", "kanban", "calendar", "gantt", "spreadsheet"];
    const available = boards.filter((key) => views[key]);
    const selected = available.find((key) => key === board) ?? available[0];
    if (!selected) return;
    if (projectStore.activeBoard !== selected) projectStore.setActiveBoard(selected);
    // Keep filters and fragments intact and avoid adding an extra entry to Back history.
    if (board !== selected) router.replace(setQueryParam(router.asPath, "board", selected));
  }, [board, projectStore, router, views]);

  return (
    <div className="relative flex w-full items-center gap-4 px-5">
      {/* project detail */}
      <div className="flex flex-shrink-0 items-center gap-2">
        <div className="flex h-4 w-4 items-center justify-center">
          {projectStore.project ? (
            projectStore.project?.emoji ? (
              <span className="grid h-7 w-7 flex-shrink-0 place-items-center rounded uppercase">
                {renderEmoji(projectStore.project.emoji)}
              </span>
            ) : projectStore.project?.icon_prop ? (
              <div className="grid h-7 w-7 flex-shrink-0 place-items-center">
                {renderEmoji(projectStore.project.icon_prop)}
              </div>
            ) : (
              <span className="grid h-7 w-7 flex-shrink-0 place-items-center rounded bg-gray-700 uppercase text-white">
                {projectStore.project?.name.charAt(0)}
              </span>
            )
          ) : (
            <span className="grid h-7 w-7 flex-shrink-0 place-items-center rounded uppercase">
              <Briefcase className="h-4 w-4" />
            </span>
          )}
        </div>
        <div className="line-clamp-1 max-w-[300px] overflow-hidden text-lg font-medium">
          {projectStore?.project?.name || `...`}
        </div>
      </div>

      {/* issue search bar */}
      <div className="w-full">{/* <NavbarSearch /> */}</div>

      {/* issue views */}
      <div className="relative flex flex-shrink-0 items-center gap-1 transition-all delay-150 ease-in-out">
        <NavbarIssueBoardView />
      </div>

      {/* issue filters */}
      <div className="relative flex flex-shrink-0 items-center gap-1 transition-all delay-150 ease-in-out">
        <IssueFiltersDropdown />
      </div>

      {/* theming */}
      <div className="relative flex-shrink-0">
        <NavbarTheme />
      </div>

      {user ? (
        <div className="flex items-center gap-2 rounded border border-custom-border-200 p-2">
          <Avatar name={user?.display_name} src={user?.avatar} shape="square" size="sm" />
          <h6 className="text-xs font-medium">{user.display_name}</h6>
        </div>
      ) : (
        <div className="flex-shrink-0">
          <Link to={`/?next_path=${encodeURIComponent(router.asPath)}`}>
            <Button variant="outline-primary">Sign in</Button>
          </Link>
        </div>
      )}
    </div>
  );
});

export default IssueNavbar;
