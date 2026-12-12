import { InstanceAdminSidebarMenu, InstanceHelpSection, InstanceSidebarDropdown } from "components/instance";
import { SidebarPanel } from "components/navigation/sidebar-panel";

export const InstanceAdminSidebar = () => (
  <SidebarPanel label="Instance navigation">
    <InstanceSidebarDropdown />
    <InstanceAdminSidebarMenu />
    <InstanceHelpSection />
  </SidebarPanel>
);
