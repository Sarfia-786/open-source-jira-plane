import { useCallback, useRef, useState } from "react";
import { useRouter } from "@plane/navigation";
import useSWR from "swr";
import { Command } from "cmdk";
import { Dialog } from "@headlessui/react";
import { observer } from "mobx-react-lite";
import { ArrowLeft, FolderPlus, Layers, Search, Settings } from "lucide-react";
import { useApplication, useEventTracker } from "hooks/store";
import useDebounce from "hooks/use-debounce";
import useToast from "hooks/use-toast";
import { WorkspaceService } from "services/workspace.service";
import {
  CommandPaletteThemeActions,
  CommandPaletteHelpActions,
  CommandPaletteIssueActions,
  CommandPaletteProjectActions,
  CommandPaletteWorkspaceSettingsActions,
  CommandPaletteSearchResults,
} from "./actions";
import { PageActions } from "./actions/page-actions";
import { useCommandContext } from "./context";
import { Menu, Option, Panel } from "./option";

const service = new WorkspaceService();
const prompts: Record<Panel, string> = {
  main: "Type a command or search...",
  theme: "Change interface theme",
  settings: "Search workspace settings",
  state: "Change state",
  priority: "Change priority",
  assignee: "Toggle assignee",
  labels: "Toggle label",
  cycle: "Change cycle",
  modules: "Toggle module",
  estimate: "Change estimate",
  start: "Start date",
  target: "Due date",
  "delete-page": "Delete archived page?",
  projects: "Switch project",
  workspaces: "Switch workspace",
};

const matches = (value: string, search: string) => {
  if (value.startsWith("result:")) return 0.5;
  const words = search.trim().toLowerCase().split(/\s+/);
  return words.every((word) => value.toLowerCase().includes(word)) ? 1 : 0;
};

export const CommandModal = observer(() => {
  const { commandPalette } = useApplication();
  const router = useRouter();
  const context = useCommandContext();
  const { workspace, project, issue, page, canCreateIssue, canCreateProject } = context;
  const { setTrackElement } = useEventTracker();
  const { setToastAlert } = useToast();
  const [panel, setPanel] = useState<Panel>("main");
  const [term, setTerm] = useState("");
  const [wide, setWide] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  // The touch-device dialog can mount its focus trap after the initial render.
  const focusInput = useCallback((element: HTMLInputElement | null) => {
    input.current = element;
    if (!element) return;
    element.focus({ preventScroll: true });
    const frame = requestAnimationFrame(() => {
      if (document.activeElement === document.body || document.activeElement?.getAttribute("role") === "dialog")
        element.focus({ preventScroll: true });
    });
    return () => {
      cancelAnimationFrame(frame);
      input.current = null;
    };
  }, []);
  const query = panel === "main" ? term.trim() : "";
  const delayed = useDebounce(query, 300);
  const projectId = project?.id;
  // A late response must never replace another query's results or a property picker.
  const { data, error, isLoading } = useSWR(
    workspace && query && query === delayed ? ["palette-search", workspace, projectId, wide, query] : null,
    () =>
      service.searchWorkspace(workspace, {
        project_id: projectId,
        search: query,
        workspace_search: !projectId || wide,
      }),
    { revalidateOnFocus: false, shouldRetryOnError: false }
  );
  const loading = !!workspace && !!query && (query !== delayed || isLoading);
  const close = () => commandPalette.toggleCommandPaletteModal(false);
  const open = (next: Panel) => {
    setTerm("");
    setPanel(next);
  };
  const run: Menu["run"] = async (action) => {
    close();
    try {
      await action();
    } catch {
      setToastAlert({
        type: "error",
        title: "Command failed",
        message: "Check your access or connection and try again.",
      });
    }
  };
  const menu = { panel, open, close, run };
  const main = panel === "main";
  const creation = (action: () => void) =>
    run(() => {
      setTrackElement("Command palette");
      action();
    });
  return (
    <Dialog open onClose={close} initialFocus={input} className="fixed inset-0 z-50 overflow-y-auto p-3 sm:pt-[12vh]">
      <div className="fixed inset-0 bg-custom-backdrop" aria-hidden />
      <Dialog.Panel
        className="relative mx-auto w-full max-w-2xl overflow-hidden rounded-xl border border-custom-border-200 bg-custom-background-100 text-custom-text-100 shadow-custom-shadow-md"
        onKeyDown={(event: React.KeyboardEvent) => {
          if (event.nativeEvent.isComposing) return;
          if (
            event.key === "Escape" ||
            (!main && event.key === "Backspace" && !term && event.target === input.current)
          ) {
            event.preventDefault();
            event.stopPropagation();
            if (main) close();
            else open("main");
          }
        }}
      >
        <div className="flex items-center justify-between gap-2 px-4 pt-3 text-xs text-custom-text-200">
          {!main && (
            <button type="button" aria-label="Back to commands" onClick={() => open("main")}>
              <ArrowLeft size={16} />
            </button>
          )}
          <Dialog.Title className="min-w-0 flex-1 truncate font-medium">
            {main
              ? issue
                ? `${project?.identifier}-${issue.sequence_id} · ${issue.name}`
                : project?.name || "Commands"
              : prompts[panel]}
          </Dialog.Title>
          {main && project && (
            <button
              type="button"
              aria-label="Search entire workspace"
              aria-pressed={wide}
              className="rounded bg-custom-background-90 px-2 py-1"
              onClick={() => {
                setWide(!wide);
                input.current?.focus();
              }}
            >
              {wide ? "Entire workspace" : "This project"}
            </button>
          )}
        </div>
        <Command
          key={panel}
          shouldFilter={panel !== "start" && panel !== "target"}
          label={prompts[panel]}
          loop
          filter={matches}
          onKeyDownCapture={(event) => {
            if (event.nativeEvent.isComposing && event.key === "Enter") event.stopPropagation();
          }}
        >
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-custom-text-200"
              aria-hidden
            />
            <Command.Input
              ref={focusInput}
              data-autofocus
              className="w-full border-0 border-b border-custom-border-200 bg-transparent p-4 pl-11 text-sm outline-none focus:ring-0"
              placeholder={prompts[panel]}
              value={term}
              onValueChange={setTerm}
            />
          </div>
          <Command.List className="max-h-[55vh] overflow-y-auto p-2">
            {main && (canCreateIssue || canCreateProject) && (
              <Command.Group heading="Create">
                {canCreateIssue && (
                  <Option
                    label="Create new issue"
                    alias="create issue work item"
                    icon={<Layers size={15} />}
                    shortcut="C"
                    onSelect={() => creation(() => commandPalette.toggleCreateIssueModal(true))}
                  />
                )}
                {canCreateProject && (
                  <Option
                    label="Create new project"
                    alias="create project"
                    shortcut="P"
                    icon={<FolderPlus size={15} />}
                    onSelect={() => creation(() => commandPalette.toggleCreateProjectModal(true))}
                  />
                )}
              </Command.Group>
            )}
            {issue && project && (
              <CommandPaletteIssueActions term={term} issue={issue} project={project} menu={menu} context={context} />
            )}
            {page && project && <PageActions pageId={page} projectId={project.id} menu={menu} context={context} />}
            <CommandPaletteProjectActions menu={menu} context={context} />
            {main && (
              <>
                <Command.Group heading="Preferences">
                  {workspace && (
                    <Option
                      label="Workspace settings"
                      alias="search settings"
                      icon={<Settings size={15} />}
                      more
                      onSelect={() => open("settings")}
                    />
                  )}
                  <Option label="Change interface theme" more onSelect={() => open("theme")} />
                  <Option
                    label="Create new workspace"
                    icon={<FolderPlus size={15} />}
                    onSelect={() => run(() => router.push("/create-workspace"))}
                  />
                </Command.Group>
                <CommandPaletteHelpActions closePalette={close} />
                {loading && <Command.Loading>Searching…</Command.Loading>}
                {query && !loading && error && (
                  <p role="status" className="p-2 text-xs text-custom-text-200">
                    Search unavailable. Local commands still work.
                  </p>
                )}
                {query && !loading && data?.results && (
                  <CommandPaletteSearchResults closePalette={close} results={data} />
                )}
              </>
            )}
            {panel === "theme" && <CommandPaletteThemeActions closePalette={close} />}
            {panel === "settings" && workspace && <CommandPaletteWorkspaceSettingsActions closePalette={close} />}
            {!loading && panel !== "start" && panel !== "target" && (
              <Command.Empty className="p-5 text-center text-sm text-custom-text-200">
                No matching commands or results
              </Command.Empty>
            )}
          </Command.List>
        </Command>
        <div className="flex justify-end gap-4 border-t border-custom-border-200 px-4 py-2 text-xs text-custom-text-300">
          <span>↑ ↓ Navigate</span>
          <span>Enter Select</span>
          <span>Esc {main ? "Close" : "Back"}</span>
        </div>
      </Dialog.Panel>
    </Dialog>
  );
});
