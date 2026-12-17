import { FileEdit } from "lucide-react";
import { Link } from "react-router";
import { useRouter } from "@plane/navigation";
import { calculateTimeAgo } from "helpers/date-time.helper";
import { Draft, HomeScope, HomeSettings, homeService } from "services/workspace-home.service";
import { Actions, Editor, fieldStyle, listStyle, useItems, Widget } from "./widget";

export function Drafts({ scope, settings }: { scope: HomeScope; settings: HomeSettings }) {
  const { items, edit, editing, run, remove, status } = useItems(scope, "drafts");
  const router = useRouter();
  const current = items.find((item) => item.id === editing);
  const { projects, project_drafts: projectDrafts } = settings;
  const publish = (draft: Draft) => {
    const project = projects.find((item) => item.id === draft.project_id);
    if (
      !project ||
      !window.confirm(`Publish “${draft.name}” as an issue in ${project.name}? Project members will be able to see it.`)
    )
      return;
    void run(async () => {
      const issue = await homeService.publish(scope.slug, draft.id);
      await router.push(`/${scope.slug}/projects/${issue.project_id}/issues/${issue.id}`);
    });
  };
  return (
    <Widget
      title="Drafts"
      icon={<FileEdit size={17} />}
      status={status}
      addLabel="Add draft"
      onAdd={editing ? undefined : () => edit("new")}
      empty={
        !editing && !items.length && !projectDrafts.length
          ? "Save a private work item. Choose its project when you’re ready."
          : undefined
      }
    >
      {editing ? (
        <Editor
          label="Save draft"
          cancel={() => edit()}
          onSave={(form) =>
            run(() =>
              homeService.save(scope.slug, "drafts", editing === "new" ? undefined : editing, {
                name: String(form.get("name")),
                description: String(form.get("description")),
                project_id: String(form.get("project_id")) || null,
              })
            )
          }
        >
          <label className="block">
            Draft title
            <input className={fieldStyle} name="name" defaultValue={current?.name} required maxLength={255} />
          </label>
          <label className="block">
            Description
            <textarea
              className={fieldStyle}
              name="description"
              rows={4}
              defaultValue={current?.description}
              maxLength={20000}
            />
          </label>
          <label className="block">
            Project
            <select className={fieldStyle} name="project_id" defaultValue={current?.project_id ?? ""}>
              <option value="">Choose later</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.identifier} · {project.name}
                </option>
              ))}
            </select>
          </label>
          <p>Only you can see this draft until you publish it.</p>
        </Editor>
      ) : (
        <div className="max-h-72 overflow-y-auto">
          <ul className={listStyle}>
            {items.map((draft) => {
              const project = projects.find((item) => item.id === draft.project_id);
              return (
                <li key={draft.id} className="flex items-center gap-2 py-2">
                  <button
                    type="button"
                    className="min-w-0 flex-1 text-left hover:text-custom-primary-100"
                    onClick={() => edit(draft.id)}
                  >
                    <span className="block truncate text-sm font-medium">{draft.name}</span>
                    <span className="block truncate text-xs text-custom-text-300">
                      {project?.name ?? "Choose a project"} · {calculateTimeAgo(draft.updated_at)}
                    </span>
                  </button>
                  {project && (
                    <button
                      type="button"
                      className="text-xs font-medium text-custom-primary-100"
                      onClick={() => publish(draft)}
                    >
                      Publish
                    </button>
                  )}
                  <Actions
                    name={draft.name}
                    edit={() => edit(draft.id)}
                    remove={() => remove(draft.id, "Discard this private draft?")}
                  />
                </li>
              );
            })}
          </ul>
          {!!projectDrafts.length && (
            <h4 className="mt-3 text-xs font-medium text-custom-text-300">Recently saved in projects</h4>
          )}
          {projectDrafts.map((item) => (
            <Link
              key={item.id}
              to={`/${scope.slug}/projects/${item.project_id}/draft-issues`}
              className="block truncate py-1.5 text-sm hover:text-custom-primary-100"
            >
              {item.project__identifier} · {item.name}
            </Link>
          ))}
        </div>
      )}
    </Widget>
  );
}
