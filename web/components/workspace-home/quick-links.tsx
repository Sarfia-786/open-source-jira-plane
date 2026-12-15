import { ExternalLink, Link2, Pin, PinOff } from "lucide-react";
import { HomeScope, homeService } from "services/workspace-home.service";
import { Actions, Editor, fieldStyle, iconStyle, listStyle, useItems, Widget } from "./widget";

export function QuickLinks(scope: HomeScope) {
  const { items, edit, editing, run, remove, status } = useItems(scope, "quick-links");
  const current = items.find((item) => item.id === editing);
  return (
    <Widget
      title="Quick links"
      icon={<Link2 size={17} />}
      status={status}
      addLabel="Add quick link"
      onAdd={editing ? undefined : () => edit("new")}
      empty={!editing && !items.length ? "Pin the links you use most." : undefined}
    >
      {editing ? (
        <Editor
          label="Save link"
          cancel={() => edit()}
          onSave={(form) =>
            run(() =>
              homeService.save(scope.slug, "quick-links", editing === "new" ? undefined : editing, {
                title: String(form.get("title")),
                url: String(form.get("url")),
                pinned: form.has("pinned"),
              })
            )
          }
        >
          <label className="block">
            Link title
            <input className={fieldStyle} name="title" defaultValue={current?.title} required maxLength={120} />
          </label>
          <label className="block">
            URL
            <input
              className={fieldStyle}
              name="url"
              type="url"
              placeholder="https://example.com"
              defaultValue={current?.url}
              required
              maxLength={2048}
            />
          </label>
          <label className="flex items-center gap-2">
            <input name="pinned" type="checkbox" defaultChecked={current?.pinned ?? true} />
            Pin to top
          </label>
        </Editor>
      ) : (
        <ul className={listStyle}>
          {items.map((link) => (
            <li key={link.id} className="flex items-center gap-2 py-2">
              <button
                type="button"
                aria-label={`${link.pinned ? "Unpin" : "Pin"} ${link.title}`}
                className={iconStyle}
                onClick={() =>
                  run(() => homeService.save(scope.slug, "quick-links", link.id, { pinned: !link.pinned }))
                }
              >
                {link.pinned ? <Pin size={15} className="text-custom-primary-100" /> : <PinOff size={15} />}
              </button>
              <a
                target="_blank"
                rel="noopener noreferrer"
                href={link.url}
                title={link.url}
                className="min-w-0 flex-1 hover:text-custom-primary-100"
              >
                <span className="flex items-center gap-1 text-sm font-medium">
                  <span className="truncate">{link.title}</span>
                  <ExternalLink size={12} className="shrink-0" />
                </span>
                <span className="block truncate text-xs text-custom-text-300">
                  {link.url.replace(/^https?:\/\//i, "")}
                </span>
              </a>
              <Actions
                name={link.title}
                edit={() => edit(link.id)}
                remove={() => remove(link.id, "Remove this quick link?")}
              />
            </li>
          ))}
        </ul>
      )}
    </Widget>
  );
}
