import { Menu } from "lucide-react";
import { observer } from "mobx-react-lite";
import { useApplication } from "hooks/store";

export const SidebarHamburgerToggle = observer(() => {
  const { theme } = useApplication();
  return (
    <button
      type="button"
      aria-label="Open sidebar"
      aria-expanded={!theme.sidebarCollapsed}
      aria-controls={theme.sidebarCollapsed ? undefined : "app-sidebar"}
      aria-haspopup="dialog"
      className="grid h-9 w-9 shrink-0 place-items-center rounded bg-custom-background-80 text-custom-text-200 hover:bg-custom-background-90 focus-visible:ring-2 focus-visible:ring-custom-primary-100 md:hidden"
      onClick={() => theme.toggleSidebar(false)}
    >
      <Menu size={18} aria-hidden />
    </button>
  );
});
