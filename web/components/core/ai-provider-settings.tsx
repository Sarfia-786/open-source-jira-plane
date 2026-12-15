import { FormEvent, useState } from "react";
import { observer } from "mobx-react-lite";
import useSWR from "swr";
import { Button, Spinner } from "@plane/ui";
import { useUser } from "hooks/store";
import useToast from "hooks/use-toast";
import { AI_PROVIDERS, AIProvider, aiService, ProviderSettings, settingsPath } from "services/ai.service";

type Props = { workspaceSlug?: string };

export const AIProviderSettings = observer(({ workspaceSlug }: Props) => {
  const { currentUser } = useUser();
  const { data, error, mutate } = useSWR(currentUser ? [settingsPath(workspaceSlug), currentUser.id] : null, () =>
    aiService.settings(workspaceSlug)
  );
  if (error) return <p role="alert">Unable to load AI settings. Check your access and reload.</p>;
  if (!data) return <Spinner />;

  return (
    <ProviderForm
      key={JSON.stringify([currentUser?.id, workspaceSlug, data.configuration])}
      workspaceSlug={workspaceSlug}
      settings={data}
      onChange={(updated) => mutate(updated, false)}
    />
  );
});

const ProviderForm = ({
  settings: { configuration, defaults },
  workspaceSlug,
  onChange,
}: Props & { settings: ProviderSettings; onChange: (settings: ProviderSettings) => void }) => {
  const { setToastAlert } = useToast();
  const [provider, setProvider] = useState<AIProvider>(configuration?.provider ?? "openai");
  const [model, setModel] = useState(configuration?.model ?? "");
  const [key, setKey] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (saving || !key.trim()) return;
    setSaving(true);
    setError("");
    try {
      const updated = await aiService.saveSettings(
        { provider, model: model.trim(), api_key: key.trim() },
        workspaceSlug
      );
      setKey("");
      onChange(updated);
      setToastAlert({ type: "success", title: "AI provider saved" });
    } catch {
      setError("Could not save the provider. Check your key, model ID and permissions.");
    } finally {
      setSaving(false);
    }
  };

  const remove = async () => {
    if (!window.confirm("Remove this AI provider and its key? The next configured provider will be used.")) return;
    setSaving(true);
    setError("");
    try {
      await aiService.removeSettings(workspaceSlug);
      onChange({ configuration: null, defaults });
      setToastAlert({ type: "success", title: "AI provider removed" });
    } catch {
      setError("Could not remove this provider. Check your permissions and try again.");
    } finally {
      setSaving(false);
    }
  };

  const input = "block w-full rounded-md border border-custom-border-200 bg-custom-background-100 px-3 py-2 text-sm";
  return (
    <form className="max-w-2xl space-y-5 text-sm text-custom-text-100" onSubmit={save}>
      <div className="space-y-2 border-b border-custom-border-100 pb-4">
        <h2 className="text-xl font-medium">AI assistant</h2>
        <p className="text-custom-text-200">
          {workspaceSlug
            ? "Project editors can use this workspace key in Pages and work items. Their personal settings take priority."
            : "Your personal provider takes priority in all your workspaces. Removing it restores the workspace or instance default."}
        </p>
        <p className="text-custom-text-200">
          Generating text sends the displayed content to the selected provider and may incur charges.
        </p>
        <p role="status" className="font-medium">
          {configuration
            ? `Saved provider · ${AI_PROVIDERS[configuration.provider]} · ${configuration.model}`
            : `No ${workspaceSlug ? "workspace" : "personal"} provider saved`}
        </p>
      </div>
      <fieldset disabled={saving} className="space-y-4">
        <div>
          <label className="mb-1 block" htmlFor="ai-provider">
            Provider
          </label>
          <select
            id="ai-provider"
            value={provider}
            className={input}
            onChange={(event) => {
              setProvider(event.target.value as AIProvider);
              setModel("");
              setKey("");
              setError("");
            }}
          >
            {Object.entries(AI_PROVIDERS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="mb-1 block" htmlFor="ai-model">
            Model ID (optional)
          </label>
          <input
            id="ai-model"
            className={input}
            maxLength={128}
            value={model}
            onChange={(e) => setModel(e.target.value)}
            placeholder={defaults[provider]}
          />
          <p className="mt-1 text-xs text-custom-text-300">Leave blank to use {defaults[provider]}.</p>
        </div>
        <div>
          <label className="mb-1 block" htmlFor="ai-key">
            API key
          </label>
          <input
            className={input}
            type="password"
            id="ai-key"
            autoComplete="new-password"
            required
            maxLength={2048}
            value={key}
            onChange={(e) => setKey(e.target.value)}
          />
          <p className="mt-1 text-xs text-custom-text-300">
            Enter a key each time you save. Saved keys are encrypted and never displayed.
          </p>
        </div>
        {error && (
          <p role="alert" className="text-red-500">
            {error}
          </p>
        )}
        <div className="flex gap-3">
          <Button type="submit" variant="primary" disabled={saving || !key.trim()}>
            Save provider
          </Button>
          {configuration && (
            <Button type="button" variant="neutral-primary" disabled={saving} onClick={remove}>
              Remove provider
            </Button>
          )}
        </div>
      </fieldset>
    </form>
  );
};
