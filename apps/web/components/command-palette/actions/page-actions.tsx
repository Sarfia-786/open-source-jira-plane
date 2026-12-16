import { useRouter } from "@plane/navigation";
import { Command } from "cmdk";
import { observer } from "mobx-react-lite";
import { useProjectPages } from "hooks/store/use-project-page";
import { EUserProjectRoles } from "constants/project";
import { copyTextToClipboard } from "helpers/string.helper";
import { CommandContext } from "../context";
import { focusField, Menu, Option } from "../option";

type Props = { pageId: string; projectId: string; menu: Menu; context: CommandContext };

export const PageActions = observer(({ pageId, projectId, menu, context }: Props) => {
  const { workspace, role, canEdit, currentUser } = context;
  const pages = useProjectPages();
  const router = useRouter();
  const archived = pages.projectArchivedPageMap[projectId]?.[pageId];
  const page = archived ?? pages.projectPageMap[projectId]?.[pageId];
  if (!page) return null;
  const owner = page.owned_by === currentUser?.id;
  const canManage = canEdit && (owner || role === EUserProjectRoles.ADMIN);
  const base = `/${workspace}/projects/${projectId}/pages`;
  if (menu.panel === "delete-page" && canManage && archived)
    return (
      <Command.Group heading={page.name}>
        <Option label="Cancel" onSelect={() => menu.open("main")} />
        <Option
          label="Permanently delete page"
          onSelect={() =>
            menu.run(async () => {
              await pages.deletePage(workspace, projectId, pageId);
              await router.replace(base);
            })
          }
        />
      </Command.Group>
    );
  if (menu.panel !== "main") return null;
  return (
    <Command.Group heading={page.name || "Page"}>
      <Option
        label="Copy page link"
        alias="url"
        onSelect={() => menu.run(() => copyTextToClipboard(window.location.href))}
      />
      {canEdit && !archived && (
        <>
          {!page.is_locked && (
            <>
              <Option
                label="Rename page"
                alias="edit page title"
                onSelect={() => menu.run(() => focusField(".page-renderer > input"))}
              />
              <Option
                label="Edit page content"
                alias="write document"
                onSelect={() => menu.run(() => focusField('.page-renderer [contenteditable="true"]'))}
              />
            </>
          )}
          <Option
            label={page.is_locked ? "Unlock page" : "Lock page"}
            onSelect={() => menu.run(page.is_locked ? page.unlockPage : page.lockPage)}
          />
          <Option
            label={page.is_favorite ? "Remove page from favorites" : "Add page to favorites"}
            alias="star page"
            onSelect={() => menu.run(page.is_favorite ? page.removeFromFavorites : page.addToFavorites)}
          />
          {owner && (
            <Option
              label={page.access === 0 ? "Make page private" : "Make page public"}
              onSelect={() => menu.run(page.access === 0 ? page.makePrivate : page.makePublic)}
            />
          )}
          <Option
            label="Duplicate page"
            onSelect={() =>
              menu.run(async () => {
                const copy = await pages.createPage(workspace, projectId, {
                  name: `Copy of ${page.name}`,
                  description_html: page.description_html,
                  access: page.access,
                });
                await router.push(`${base}/${copy.id}`);
              })
            }
          />
        </>
      )}
      {canManage && (
        <Option
          label={archived ? "Restore page" : "Archive page"}
          onSelect={() =>
            menu.run(() =>
              archived
                ? pages.restorePage(workspace, projectId, pageId)
                : pages.archivePage(workspace, projectId, pageId)
            )
          }
        />
      )}
      {canManage && archived && <Option label="Delete page" more onSelect={() => menu.open("delete-page")} />}
    </Command.Group>
  );
});
