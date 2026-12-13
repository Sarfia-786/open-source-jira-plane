import { StickyNote } from "lucide-react";
import { HomeScope, Sticky, homeService } from "services/workspace-home.service";
import { calculateTimeAgo } from "helpers/date-time.helper";
import { Actions, Editor, fieldStyle, useItems, Widget } from "./widget";

const colors = {
  amber: "bg-amber-400/10 border-amber-400/40",
  green: "bg-emerald-400/10 border-emerald-400/40",
  blue: "bg-blue-400/10 border-blue-400/40",
  rose: "bg-rose-400/10 border-rose-400/40",
};

export function Stickies(scope: HomeScope) {
  const { items, edit, editing, run, remove, status } = useItems(scope, "stickies");
  const current = items.find((item) => item.id === editing);
  return (
    <Widget
      title="Sticky notes"
      icon={<StickyNote size={17} />}
      status={status}
      addLabel="Add sticky note"
      onAdd={editing ? undefined : () => edit("new")}
      empty={!editing && !items.length ? "Write a private note or reminder." : undefined}
    >
      {editing ? (
        <Editor
          label="Save note"
          cancel={() => edit()}
          onSave={(form) =>
            run(() =>
              homeService.save(scope.slug, "stickies", editing === "new" ? undefined : editing, {
                body: String(form.get("body")),
                color: form.get("color") as Sticky["color"],
              })
            )
          }
        >
          <label className="block">
            Note
            <textarea
              className={fieldStyle}
              name="body"
              rows={5}
              defaultValue={current?.body}
              maxLength={4000}
              required
            />
          </label>
          <label className="block">
            Color
            <select className={fieldStyle} name="color" defaultValue={current?.color ?? "amber"}>
              {Object.keys(colors).map((color) => (
                <option value={color} key={color}>
                  {color[0].toUpperCase() + color.slice(1)}
                </option>
              ))}
            </select>
          </label>
        </Editor>
      ) : (
        <ul
          className="grid max-h-72 gap-2 overflow-y-auto"
          style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 185px), 1fr))" }}
        >
          {items.map((note) => (
            <li
              key={note.id}
              className={`flex min-w-0 flex-col justify-between rounded-lg border p-3 ${colors[note.color]}`}
            >
              <p className="whitespace-pre-wrap break-words text-sm">{note.body}</p>
              <div className="mt-3 flex items-center justify-between gap-2 text-xs text-custom-text-300">
                <time dateTime={note.updated_at}>{calculateTimeAgo(note.updated_at)}</time>
                <Actions
                  name={`note ${note.body.slice(0, 32)}`}
                  edit={() => edit(note.id)}
                  remove={() => remove(note.id, "Delete this note?")}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </Widget>
  );
}
