import React from "react";
import { Link } from "react-router";
import { useRouter } from "@plane/navigation";
import { observer } from "mobx-react-lite";
// hooks
import { useApplication, useEventTracker, useUser } from "hooks/store";
// components
import { NotificationPopover } from "components/notifications";
// ui
import { Tooltip } from "@plane/ui";
import { Crown, Layers } from "lucide-react";
// constants
import { EUserWorkspaceRoles } from "constants/workspace";
import { SIDEBAR_MENU_ITEMS } from "constants/dashboard";
import { SIDEBAR_CLICKED } from "constants/event-tracker";
// helper
import { useFeatureAccess } from "components/r40-features/registry";
import { cn } from "helpers/common.helper";

export const WorkspaceSidebarMenu = observer(() => {
  // store hooks
  const { theme: themeStore } = useApplication();
  const { captureEvent } = useEventTracker();
  const {
    membership: { currentWorkspaceRole },
  } = useUser();
  // router
  const router = useRouter();
  const { workspaceSlug } = router.query;
  // computed
  const workspaceMemberInfo = currentWorkspaceRole || EUserWorkspaceRoles.GUEST;

  const { features } = useFeatureAccess(
    workspaceMemberInfo >= EUserWorkspaceRoles.MEMBER && typeof workspaceSlug === "string" ? workspaceSlug : "",
    true
  );

  const handleLinkClick = (itemKey: string) => {
    if (themeStore.isMobileSidebar) {
      themeStore.toggleSidebar(true);
    }
    captureEvent(SIDEBAR_CLICKED, {
      destination: itemKey,
    });
  };

  return (
    <div className="w-full cursor-pointer space-y-2 p-4">
      {SIDEBAR_MENU_ITEMS.map(
        (link) =>
          workspaceMemberInfo >= link.access && (
            <Link
              key={link.key}
              aria-label={link.label}
              className="block rounded-md focus-visible:ring-2 focus-visible:ring-custom-primary-100"
              to={`/${workspaceSlug}${link.href}`}
              onClick={() => handleLinkClick(link.key)}
            >
              <span className="my-1 block w-full">
                <Tooltip
                  tooltipContent={link.label}
                  position="right"
                  className="ml-2"
                  disabled={!themeStore?.sidebarCollapsed}
                >
                  <div
                    className={`group flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium outline-none ${
                      link.highlight(router.asPath, `/${workspaceSlug}`)
                        ? "bg-custom-primary-100/10 text-custom-primary-100"
                        : "text-custom-sidebar-text-200 hover:bg-custom-sidebar-background-80 focus:bg-custom-sidebar-background-80"
                    } ${themeStore?.sidebarCollapsed ? "justify-center" : ""}`}
                  >
                    {
                      <link.Icon
                        className={cn("h-4 w-4", {
                          "rotate-180": link.key === "active-cycles",
                        })}
                      />
                    }
                    {!themeStore?.sidebarCollapsed && link.label}
                    {!themeStore?.sidebarCollapsed && link.key === "active-cycles" && (
                      <Crown className="h-3.5 w-3.5 text-amber-400" />
                    )}
                  </div>
                </Tooltip>
              </span>
            </Link>
          )
      )}
      {features.map(({ id, slug }) => (
        <Link
          key={id}
          aria-label={slug}
          title={slug}
          to={`/${workspaceSlug}/r40-hub?feature=${id}`}
          className="flex items-center gap-2.5 rounded-md px-3 py-2 text-sm hover:bg-custom-sidebar-background-80"
          onClick={() => handleLinkClick(id)}
        >
          <Layers className="h-4 w-4 shrink-0" />
          {!themeStore?.sidebarCollapsed && <span className="truncate">{slug.replace(/-/g, " ")}</span>}
        </Link>
      ))}
      <NotificationPopover />
    </div>
  );
});
