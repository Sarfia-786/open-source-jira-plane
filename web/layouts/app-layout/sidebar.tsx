import { SidebarPanel } from "components/navigation/sidebar-panel";
import {
  WorkspaceHelpSection,
  WorkspaceSidebarDropdown,
  WorkspaceSidebarMenu,
  WorkspaceSidebarQuickAction,
} from "components/workspace";
import { ProjectSidebarList } from "components/project";

export const AppSidebar = () => (
  <SidebarPanel label="Workspace navigation">
    <WorkspaceSidebarDropdown />
    <WorkspaceSidebarQuickAction />
    <WorkspaceSidebarMenu />
    <ProjectSidebarList />
    <WorkspaceHelpSection />
  </SidebarPanel>
);
