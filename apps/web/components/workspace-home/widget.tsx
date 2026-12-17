import { useState, ReactNode, FormEvent } from "react";
import useSWR from "swr";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { Button } from "@plane/ui";
import { Collection, HomeScope, homeKey, homeService } from "services/workspace-home.service";

export const fieldStyle =
  "mt-1 w-full rounded-md border border-custom-border-200 bg-custom-background-100 px-2.5 py-2 text-sm text-custom-text-100 focus:border-custom-primary-100";
export const iconStyle =
  "rounded p-1.5 text-custom-text-300 hover:bg-custom-background-80 hover:text-custom-text-100 disabled:opacity-50";
export const listStyle = "max-h-72 divide-y divide-custom-border-100 overflow-y-auto";

export function useItems<K extends Collection>(scope: HomeScope, key: K) {
  const { data, error, mutate } = useSWR(homeKey(scope, key), () => homeService.list(scope.slug, key), {
    revalidateOnMount: true,
    shouldRetryOnError: false,
  });
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState("");
  const [editing, setEditing] = useState<string>();
  const edit = (id?: string) => {
    setFailure("");
    setEditing(id);
  };
  const run = async (operation: () => Promise<void>) => {
    if (pending) return;
    setPending(true);
    setFailure("");
    try {
      await operation();
      edit();
      await mutate();
    } catch (err) {
      const response = (err as { response?: { data?: Record<string, unknown> } })?.response?.data;
      const first = response && Object.values(response)[0];
      setFailure(
        Array.isArray(first) && typeof first[0] === "string"
          ? first[0]
          : "Could not save this change. Refresh and try again."
      );
    } finally {
      setPending(false);
    }
  };
  const remove = (id: string, message: string) => {
    if (window.confirm(message)) void run(() => homeService.remove(scope.slug, key, id));
  };
  return {
    items: data ?? [],
    editing,
    edit,
    run,
    remove,
    status: { loading: !data && !error, loadError: !!error, retry: () => void mutate(), pending, failure },
  };
}

type CardProps = {
  title: string;
  icon: ReactNode;
  children: ReactNode;
  status: { loading: boolean; loadError: boolean; retry: () => void; pending: boolean; failure: string };
  onAdd?: () => void;
  addLabel?: string;
  action?: ReactNode;
  empty?: string;
};

export function Widget({ title, icon, children, status, onAdd, addLabel, action, empty }: CardProps) {
  return (
    <section
      aria-label={title}
      className="h-full min-w-0 rounded-xl border border-custom-border-200 bg-custom-background-100 p-4 shadow-sm"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold">
          {icon}
          {title}
        </h3>
        {!status.loadError &&
          !status.loading &&
          (onAdd ? (
            <button
              className={iconStyle}
              type="button"
              aria-label={addLabel}
              title={addLabel}
              disabled={status.pending}
              onClick={onAdd}
            >
              <Plus size={17} />
            </button>
          ) : (
            action
          ))}
      </div>
      {status.failure && (
        <p role="alert" className="mb-2 text-xs text-red-500">
          {status.failure}
        </p>
      )}
      {status.loadError ? (
        <p role="alert" className="text-sm">
          Could not load {title.toLowerCase()}.{" "}
          <button type="button" className="underline" onClick={status.retry}>
            Retry
          </button>
        </p>
      ) : status.loading ? (
        <p className="text-sm text-custom-text-300">Loading…</p>
      ) : (
        <fieldset className="min-w-0" disabled={status.pending} aria-busy={status.pending}>
          {children}
          {empty && (
            <p className="rounded-lg border border-dashed border-custom-border-200 px-3 py-6 text-center text-sm text-custom-text-300">
              {empty}
            </p>
          )}
        </fieldset>
      )}
    </section>
  );
}

export function Actions({ name, edit, remove }: { name: string; edit?: () => void; remove: () => void }) {
  return (
    <div className="flex shrink-0 items-center">
      {edit && (
        <button type="button" aria-label={`Edit ${name}`} className={iconStyle} onClick={edit}>
          <Pencil size={14} />
        </button>
      )}
      <button type="button" aria-label={`Remove ${name}`} className={iconStyle} onClick={remove}>
        <Trash2 size={14} />
      </button>
    </div>
  );
}

export function Editor({
  children,
  onSave,
  cancel,
  label,
}: {
  children: ReactNode;
  onSave: (form: FormData) => void;
  cancel: () => void;
  label: string;
}) {
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSave(new FormData(event.currentTarget));
  };
  return (
    <form className="space-y-3 text-xs text-custom-text-200" onSubmit={submit}>
      {children}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="neutral-primary" onClick={cancel}>
          Cancel
        </Button>
        <Button type="submit" variant="primary">
          {label}
        </Button>
      </div>
    </form>
  );
}
