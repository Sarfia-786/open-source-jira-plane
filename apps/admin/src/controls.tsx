import React, { useState } from "react";
import type { IInstanceConfiguration } from "@plane/types";
import type { Field } from "./settings";

export const input =
  "w-full rounded-md border border-custom-border-200 bg-custom-background-100 px-3 py-2 text-sm text-custom-text-100 shadow-sm focus:border-custom-primary-100 focus:outline-none focus:ring-1 focus:ring-custom-primary-100";
export const primary =
  "inline-flex items-center justify-center rounded-md bg-custom-primary-100 px-4 py-2 text-sm font-medium text-white hover:bg-custom-primary-90 disabled:cursor-not-allowed disabled:opacity-50";
export const secondary =
  "rounded-md border border-custom-border-200 bg-custom-background-100 px-4 py-2 text-sm font-medium text-custom-text-100 hover:bg-custom-background-90 disabled:opacity-50";
export const panel =
  "rounded-lg border border-custom-border-200 bg-custom-background-100 p-5 shadow-sm sm:p-6";

export const errorText = (reason: unknown) => {
  if (reason && typeof reason === "object" && !(reason instanceof Error)) {
    const message = Object.values(reason)
      .flat()
      .find((value) => typeof value === "string");
    if (message) return message;
  }
  return "The request failed. Check your connection and try again.";
};

export function Notice({
  error,
  message,
}: {
  error?: string;
  message?: string;
}) {
  if (error)
    return (
      <p role="alert" className="text-sm font-medium text-red-500">
        {error}
      </p>
    );
  if (message)
    return (
      <p role="status" className="text-sm font-medium text-green-600">
        {message}
      </p>
    );
  return null;
}

export function Toggle({
  id,
  label,
  checked,
  onChange,
}: {
  id: string;
  label: string;
  checked: boolean;
  onChange: (value: boolean) => void;
}) {
  return (
    <label className="inline-flex cursor-pointer items-center gap-3 text-sm font-medium text-custom-text-100">
      <input
        id={id}
        className="h-4 w-4 shrink-0"
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      {label}
    </label>
  );
}

type FieldProps = {
  field: Field;
  saved: IInstanceConfiguration;
  draft?: string;
  change: (next?: string) => void;
};

export function ConfigField({ field, saved, draft, change }: FieldProps) {
  const { key, label, type, help } = field;
  const value = draft ?? saved.value;
  const secret = saved.is_encrypted;
  const clear = secret && draft === "" && saved.configured;
  const control = {
    id: key,
    className: input,
    value,
    "aria-describedby": key + "-hint",
  };
  return (
    <div className="space-y-1.5">
      {type === "switch" ? (
        <Toggle
          id={key}
          label={label}
          checked={value === "1"}
          onChange={(v) => change(v ? "1" : "0")}
        />
      ) : (
        <>
          <label
            htmlFor={key}
            className="block text-sm font-medium text-custom-text-100"
          >
            {label}
          </label>
          {type === "policy" ? (
            <select {...control} onChange={(e) => change(e.target.value)}>
              <option value="all">All signed-in users</option>
              <option value="admins">Instance admins only</option>
              <option value="allowlist">
                Instance admins and listed users
              </option>
            </select>
          ) : type === "addresses" ? (
            <textarea
              {...control}
              rows={5}
              spellCheck={false}
              onChange={(e) => change(e.target.value)}
            />
          ) : (
            <input
              {...control}
              name={key}
              type={secret ? "password" : type === "port" ? "number" : "text"}
              autoComplete={secret ? "new-password" : "off"}
              maxLength={4096}
              min={type === "port" ? 1 : undefined}
              max={type === "port" ? 65535 : undefined}
              placeholder={
                secret && saved.configured
                  ? "Saved securely · enter a replacement"
                  : ""
              }
              disabled={clear}
              spellCheck={false}
              onChange={(e) =>
                change(secret && !e.target.value ? undefined : e.target.value)
              }
            />
          )}
          {secret && saved.configured && (
            <Toggle
              id={key + "-clear"}
              label={`Remove saved ${label}`}
              checked={clear}
              onChange={(v) => change(v ? "" : undefined)}
            />
          )}
        </>
      )}
      <div
        id={key + "-hint"}
        className="break-words text-xs leading-5 text-custom-text-300"
      >
        {help && <p>{help}</p>}
        <code className="text-[11px]">{key}</code>
      </div>
    </div>
  );
}

export function FirstAdmin({
  register,
}: {
  register: (email: string, password: string) => Promise<void>;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await register(
        String(data.get("email")).trim(),
        String(data.get("password")),
      );
    } catch (reason) {
      setError(errorText(reason));
      setBusy(false);
    }
  }
  return (
    <main className="flex h-full items-start justify-center overflow-y-auto bg-custom-background-90 p-5 sm:pt-24">
      <form onSubmit={submit} className={panel + " w-full max-w-md space-y-5"}>
        <p className="text-xs font-semibold uppercase tracking-wider text-custom-primary-100">
          God Mode
        </p>
        <h1 className="text-2xl font-semibold text-custom-text-100">
          Set up your first admin
        </h1>
        <p className="text-sm leading-6 text-custom-text-200">
          Use your own email and a strong password. If you already have an
          account, enter its current password. This account will control the
          entire instance.
        </p>
        <div className="space-y-1">
          <label htmlFor="admin-email" className="text-sm font-medium">
            Admin email
          </label>
          <input
            className={input}
            type="email"
            autoComplete="username"
            name="email"
            id="admin-email"
            required
          />
        </div>
        <div className="space-y-1">
          <label htmlFor="admin-password" className="text-sm font-medium">
            Password
          </label>
          <input
            className={input}
            type="password"
            name="password"
            autoComplete="new-password"
            id="admin-password"
            required
          />
        </div>
        <Notice error={error} />
        <button className={primary + " w-full"} disabled={busy} type="submit">
          {busy ? "Setting up…" : "Set up instance"}
        </button>
      </form>
    </main>
  );
}
