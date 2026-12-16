import { useRouter } from "@plane/navigation";
import { Command } from "cmdk";
import { observer } from "mobx-react-lite";
import { ArrowRight, PanelLeft, Plus } from "lucide-react";
import { useApplication, useEventTracker, useProject, useWorkspace, useIssueDetail } from "hooks/store";
import { SIDEBAR_MENU_ITEMS } from "constants/dashboard";
import { CommandContext } from "../context";
import { Menu, Option } from "../option";

type Props = { menu: Menu; context: CommandContext };

export const CommandPaletteProjectActions = observer(({ menu, context }: Props) => {
  const { workspace, project, canEdit, membership } = context;
  const { theme, commandPalette } = useApplication();
  const { setPeekIssue } = useIssueDetail();
  const { setTrackElement } = useEventTracker();
  const projects = useProject();
  const { workspaces } = useWorkspace();
  const router = useRouter();
  const go = (href: string) =>
    menu.run(() => {
      setPeekIssue(undefined);
      return router.push(href);
    });

  if (menu.panel === "projects")
    return (
      <>
        {projects.joinedProjectIds.map((id) => {
          const item = projects.getProjectById(id);
          return (
            item && (
              <Option
                key={id}
                label={item.name}
                alias={`${item.identifier} ${id}`}
                checked={project?.id === id}
                onSelect={() => go(`/${workspace}/projects/${id}/issues`)}
              />
            )
          );
        })}
      </>
    );
  if (menu.panel === "workspaces")
    return (
      <>
        {Object.values(workspaces).map((item) => (
          <Option
            key={item.id}
            label={item.name}
            alias={item.slug}
            checked={workspace === item.slug}
            onSelect={() => go(`/${item.slug}`)}
          />
        ))}
      </>
    );
  if (menu.panel !== "main") return null;
  const destinations = project
    ? [
        { key: "issues", label: "Work Items", alias: "issues board", enabled: true },
        {
          key: "cycles",
          label: "Cycles",
          enabled: project.cycle_view,
          create: commandPalette.toggleCreateCycleModal,
          shortcut: "Q",
          name: "cycle",
        },
        {
          key: "modules",
          label: "Modules",
          enabled: project.module_view,
          create: commandPalette.toggleCreateModuleModal,
          shortcut: "M",
          name: "module",
        },
        {
          key: "views",
          label: "Views",
          enabled: project.issue_views_view,
          create: commandPalette.toggleCreateViewModal,
          shortcut: "V",
          name: "view",
        },
        {
          key: "pages",
          label: "Pages",
          enabled: project.page_view,
          create: commandPalette.toggleCreatePageModal,
          shortcut: "D",
          name: "page",
        },
        { key: "inbox", label: "Intake", alias: "inbox", enabled: project.inbox_view },
        { key: "draft-issues", label: "Draft issues", enabled: canEdit },
        { key: "archived-issues", label: "Archived issues", enabled: project.archive_in > 0 },
        { key: "settings", label: "Project settings", enabled: canEdit },
      ].filter((item) => item.enabled)
    : [];
  return (
    <>
      {project && canEdit && (
        <Command.Group heading="Create in project">
          {destinations.map(
            ({ key, create, name, shortcut }) =>
              create && (
                <Option
                  key={key}
                  label={`Create new ${name}`}
                  alias={`create ${name}`}
                  shortcut={shortcut}
                  icon={<Plus size={15} />}
                  onSelect={() =>
                    menu.run(() => {
                      setTrackElement("Command palette");
                      create(true);
                    })
                  }
                />
              )
          )}
        </Command.Group>
      )}
      {project && (
        <Command.Group heading={project.name}>
          {destinations.map(({ key, label, alias }) => (
            <Option
              key={key}
              icon={<ArrowRight size={15} />}
              label={`Go to ${label}`}
              alias={alias}
              onSelect={() => go(`/${workspace}/projects/${project.id}/${key}`)}
            />
          ))}
        </Command.Group>
      )}
      <Command.Group heading="Navigation">
        <Option
          label={theme.sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          alias="toggle sidebar"
          icon={<PanelLeft size={15} />}
          onSelect={() => menu.run(() => theme.toggleSidebar())}
        />
        {workspace && (
          <>
            <Option label="Switch project" more onSelect={() => menu.open("projects")} />
            {SIDEBAR_MENU_ITEMS.filter((item) => (membership.currentWorkspaceRole ?? 0) >= item.access).map(
              ({ key, label, Icon, href }) => (
                <Option
                  key={key}
                  icon={<Icon className="h-4 w-4" />}
                  label={`Go to ${label}`}
                  onSelect={() => go(`/${workspace}${href}`)}
                />
              )
            )}
          </>
        )}
        <Option label="Switch workspace" more onSelect={() => menu.open("workspaces")} />
        <Option label="Go to profile settings" onSelect={() => go("/profile")} />
        <Option label="Go to preferences" onSelect={() => go("/profile/preferences/theme")} />
      </Command.Group>
    </>
  );
});
