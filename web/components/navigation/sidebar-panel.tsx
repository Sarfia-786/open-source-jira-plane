import { ReactNode } from "react";
import { Dialog } from "@headlessui/react";
import { MoveLeft, X } from "lucide-react";
import { observer } from "mobx-react-lite";
import { useApplication } from "hooks/store";

export const SidebarPanel = observer(({ label, children }: { label: string; children: ReactNode }) => {
  const { theme } = useApplication();
  if (theme.isMobileSidebar) {
    const close = () => theme.toggleSidebar(true);
    return (
      <Dialog open={!theme.sidebarCollapsed} onClose={close} className="fixed inset-0 z-30">
        <div className="fixed inset-0 bg-black/30" aria-hidden />
        <Dialog.Panel
          id="app-sidebar"
          className="fixed inset-y-0 left-0 flex w-80 max-w-[92vw] flex-col overflow-y-auto bg-custom-sidebar-background-100 shadow-xl"
        >
          <div className="flex shrink-0 items-center justify-between border-b border-custom-sidebar-border-200 py-1 pl-5 pr-2">
            <Dialog.Title className="text-sm font-medium text-custom-sidebar-text-200">{label}</Dialog.Title>
            <button
              type="button"
              aria-label="Close sidebar"
              onClick={close}
              className="grid h-10 w-10 place-items-center rounded text-custom-sidebar-text-200 hover:bg-custom-sidebar-background-80 focus-visible:ring-2 focus-visible:ring-custom-primary-100"
            >
              <X size={18} aria-hidden />
            </button>
          </div>
          <div className="flex min-h-[28rem] flex-1 flex-col">{children}</div>
        </Dialog.Panel>
      </Dialog>
    );
  }

  return (
    <aside
      id="app-sidebar"
      aria-label={label}
      className={`relative z-20 hidden h-full shrink-0 flex-col border-r border-custom-sidebar-border-200 bg-custom-sidebar-background-100 motion-safe:transition-[width] md:flex ${
        theme.sidebarCollapsed ? "w-20" : "w-[280px]"
      }`}
    >
      {children}
    </aside>
  );
});

export const SidebarCollapseButton = observer(({ shortcut = false }: { shortcut?: boolean }) => {
  const { theme } = useApplication();
  const label = theme.sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar";
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      aria-expanded={!theme.sidebarCollapsed}
      aria-controls="app-sidebar"
      aria-keyshortcuts={shortcut ? "Control+b Meta+b" : undefined}
      className={`hidden place-items-center rounded-md p-1.5 text-custom-text-200 hover:bg-custom-background-90 hover:text-custom-text-100 focus-visible:ring-2 focus-visible:ring-custom-primary-100 md:grid ${
        theme.sidebarCollapsed ? "w-full" : ""
      }`}
      onClick={() => theme.toggleSidebar()}
    >
      <MoveLeft
        aria-hidden
        className={`h-3.5 w-3.5 motion-safe:duration-300 ${theme.sidebarCollapsed ? "rotate-180" : ""}`}
      />
    </button>
  );
});
