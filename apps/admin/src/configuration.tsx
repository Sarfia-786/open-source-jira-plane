import React, { useEffect, useState } from "react";
import type { IInstanceConfiguration } from "@plane/types";
import {
  ConfigField,
  errorText,
  Notice,
  panel,
  primary,
  secondary,
} from "./controls";
import { AdminClient, groups, Section } from "./settings";

type Props = { client: AdminClient; section: Exclude<Section, ""> };

export function Configuration({ client, section }: Props) {
  const [config, setConfig] = useState<IInstanceConfiguration[]>([]);
  const [changes, setChanges] = useState<Record<string, string>>({});
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const fields = groups[section];
  const dirty = Object.keys(changes).length > 0;

  useEffect(() => {
    let current = true;
    client
      .getInstanceConfigurations()
      .then((rows) => {
        if (current) setConfig(rows);
      })
      .catch(() => {
        if (current)
          setError(
            "Unable to load the instance settings. Reload to try again.",
          );
      });
    return () => {
      current = false;
    };
  }, [client]);

  function edit(row: IInstanceConfiguration, value?: string) {
    setError("");
    setMessage("");
    setChanges((previous) => {
      const next = { ...previous };
      if (value === undefined || (!row.is_encrypted && value === row.value))
        delete next[row.key];
      else next[row.key] = value;
      return next;
    });
  }

  async function apply(check = false) {
    if (busy || (check ? dirty : !dirty)) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      if (check) {
        await client.checkSMTP();
        setMessage("Connected to the SMTP server. No email was sent.");
      } else {
        const rows = await client.updateInstanceConfigurations(changes);
        setConfig(rows);
        setChanges({});
        setMessage("Settings saved. New requests use these values now.");
      }
    } catch (reason) {
      setError(errorText(reason));
    } finally {
      setBusy(false);
    }
  }

  if (!config.length)
    return error ? (
      <Notice error={error} />
    ) : (
      <p role="status">Loading settings…</p>
    );
  const saved = new Map(config.map((row) => [row.key, row]));
  const policy =
    changes.WORKSPACE_CREATION ?? saved.get("WORKSPACE_CREATION")?.value;
  if (fields.some((group) => group.fields.some(({ key }) => !saved.has(key)))) {
    return (
      <Notice error="These settings require the matching version of the instance API." />
    );
  }
  return (
    <form
      className="space-y-5"
      onSubmit={(e) => {
        e.preventDefault();
        void apply();
      }}
    >
      <fieldset disabled={busy} className="space-y-5">
        {fields.map(({ heading, help, fields: items }) => (
          <section key={heading} className={panel}>
            <h2 className="text-base font-semibold">{heading}</h2>
            <p className="mt-1 text-sm leading-6 text-custom-text-200">
              {help}
            </p>
            {(heading === "GitHub" || heading === "Google") && (
              <code className="mt-2 block break-all rounded bg-custom-background-90 px-3 py-2 text-xs">
                {window.location.origin}
                {heading === "GitHub" ? "/" : ""}
              </code>
            )}
            <div className="mt-5 space-y-5">
              {items.map((field) => {
                if (field.type === "addresses" && policy !== "allowlist")
                  return null;
                const row = saved.get(field.key)!;
                return (
                  <ConfigField
                    key={field.key}
                    field={field}
                    saved={row}
                    draft={changes[field.key]}
                    change={(next) => edit(row, next)}
                  />
                );
              })}
            </div>
          </section>
        ))}
      </fieldset>
      <div className="sticky bottom-0 flex flex-wrap items-center justify-end gap-3 border-t border-custom-border-200 bg-custom-background-90 py-4">
        <div className="mr-auto">
          <Notice message={message} error={error} />
        </div>
        {section === "email" && (
          <button
            type="button"
            disabled={busy || dirty || !saved.get("EMAIL_HOST")?.configured}
            className={secondary}
            onClick={() => void apply(true)}
          >
            Check connection
          </button>
        )}
        {dirty && (
          <button
            type="button"
            disabled={busy}
            className={secondary}
            onClick={() => {
              setChanges({});
              setError("");
            }}
          >
            Discard
          </button>
        )}
        <button className={primary} type="submit" disabled={!dirty || busy}>
          {busy ? "Working…" : "Save changes"}
        </button>
      </div>
    </form>
  );
}
