import React, { useEffect, useState } from "react";
import { ArrowLeft, LogOut, ShieldCheck } from "lucide-react";
import type { IInstance, IInstanceAdmin } from "@plane/types";
import { Configuration } from "./configuration";
import { input, primary, panel, Notice, Toggle, errorText } from "./controls";
import { AdminClient, pages, Section } from "./settings";

export { FirstAdmin } from "./controls";
export type { AdminClient, Section } from "./settings";

interface Props {
  instance: IInstance;
  client: AdminClient;
  section: Section;
}

function General({ client, instance }: Pick<Props, "instance" | "client">) {
  const [admins, setAdmins] = useState<IInstanceAdmin[]>([]);
  const [saved, setSaved] = useState(instance);
  const [name, setName] = useState(instance.instance_name ?? "");
  const [telemetry, setTelemetry] = useState(
    instance.is_telemetry_enabled ?? false,
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const dirty =
    (saved.instance_name ?? "") !== name.trim() ||
    (saved.is_telemetry_enabled ?? false) !== telemetry;

  useEffect(() => {
    client
      .getInstanceAdmins()
      .then(setAdmins)
      .catch(() => setError("Unable to load the list of administrators."));
  }, [client]);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (busy || !dirty) return;
    setBusy(true);
    setMessage("");
    setError("");
    try {
      const response = await client.updateInstanceInfo({
        instance_name: name.trim(),
        is_telemetry_enabled: telemetry,
      });
      setName(response.instance_name);
      setSaved(response);
      setMessage("Instance settings saved.");
    } catch (reason) {
      setError(errorText(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={save} className="space-y-5">
      <fieldset className={panel + " space-y-5"} disabled={busy}>
        <div className="space-y-2">
          <label htmlFor="instance-name" className="block text-sm font-medium">
            Instance name
          </label>
          <input
            autoComplete="off"
            id="instance-name"
            className={input}
            value={name}
            maxLength={255}
            required
            onChange={(e) => setName(e.target.value)}
          />
        </div>
        <div className="border-t border-custom-border-100 pt-5">
          <h2 className="font-semibold">Instance admins</h2>
          <ul className="mt-2 space-y-2 text-sm">
            {admins.map(
              (item) =>
                item.user_detail && (
                  <li
                    className="flex items-center gap-2 break-all"
                    key={item.id}
                  >
                    <ShieldCheck size={16} aria-hidden="true" />
                    {item.user_detail.email}
                  </li>
                ),
            )}
          </ul>
        </div>
      </fieldset>
      <fieldset className={panel} disabled={busy}>
        <h2 className="mb-3 font-semibold">Privacy</h2>
        <Toggle
          id="telemetry"
          label="Allow usage analytics"
          checked={telemetry}
          onChange={setTelemetry}
        />
        <p className="mt-2 text-sm leading-6 text-custom-text-200">
          {saved.telemetry_available
            ? "Turning this off stops PostHog events in background jobs and removes tracking settings on the next app configuration refresh."
            : "PostHog is disabled or unconfigured on this deployment. You can save a preference now. Collection stays off until the operator enables it."}
        </p>
      </fieldset>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Notice error={error} message={dirty ? "" : message} />
        <button
          className={primary + " ml-auto"}
          type="submit"
          disabled={!name.trim() || !dirty || busy}
        >
          {busy ? "Saving…" : "Save changes"}
        </button>
      </div>
    </form>
  );
}

export function AdminNavigation({
  instance,
  section,
  collapsed,
  signOut,
}: Pick<Props, "instance" | "section"> & {
  collapsed: boolean;
  signOut: () => Promise<void>;
}) {
  const [error, setError] = useState("");
  const labelClass = collapsed ? "sr-only" : undefined;
  const actions = `flex items-center gap-2 hover:text-custom-primary-100 ${
    collapsed ? "justify-center" : ""
  }`;
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-3">
      {!collapsed && (
        <div className="flex items-center gap-2 px-2 font-semibold">
          <ShieldCheck
            className="text-custom-primary-100"
            size={22}
            aria-hidden="true"
          />
          God Mode
          <span className="ml-auto font-mono text-xs font-normal text-custom-text-300">
            {instance.version}
          </span>
        </div>
      )}
      <nav aria-label="Instance settings" className="flex flex-col gap-1">
        {pages.map(({ id, icon: Icon, title }) => (
          <a
            key={id}
            href={id ? `/god-mode/${id}` : "/god-mode"}
            aria-current={section === id ? "page" : undefined}
            title={collapsed ? title : undefined}
            className={`flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium ${
              collapsed ? "justify-center" : ""
            } ${
              section === id
                ? "bg-custom-primary-100/10 text-custom-primary-100"
                : "text-custom-text-200 hover:bg-custom-background-90"
            }`}
          >
            <Icon size={16} aria-hidden="true" />
            <span className={labelClass}>{title}</span>
          </a>
        ))}
      </nav>
      <div className="mt-auto flex flex-col gap-4 border-t border-custom-border-100 px-2 pt-4 text-sm text-custom-text-200">
        <a href="/" title="Back to Plane" className={actions}>
          <ArrowLeft size={16} aria-hidden="true" />
          <span className={labelClass}>Back to Plane</span>
        </a>
        <button
          type="button"
          title="Sign out"
          className={actions}
          onClick={() =>
            signOut().catch(() => setError("Sign out failed. Please retry."))
          }
        >
          <LogOut size={16} aria-hidden="true" />
          <span className={labelClass}>Sign out</span>
        </button>
        <Notice error={error} />
      </div>
    </div>
  );
}

export function AdminApp({ client, instance, section }: Props) {
  const page = pages.find(({ id }) => id === section);
  return (
    <main className="min-h-0 flex-1 overflow-y-auto px-4 pb-6 pt-7 sm:px-8 md:pt-12">
      <div className="mx-auto max-w-2xl space-y-6">
        <header>
          <p className="mb-1 text-xs font-medium uppercase tracking-wider text-custom-text-300">
            Instance settings
          </p>
          <h1 className="text-2xl font-semibold tracking-tight">
            {page?.title}
          </h1>
        </header>
        {section === "" ? (
          <General client={client} instance={instance} />
        ) : (
          <Configuration key={section} client={client} section={section} />
        )}
      </div>
    </main>
  );
}
