import { RefObject, useEffect, useState } from "react";
import { Link } from "react-router";
import { useRouter } from "@plane/navigation";
import { Dialog } from "@headlessui/react";
import { Sparkle, X } from "lucide-react";
import type { EditorHandle } from "@plane/rich-text-editor";
import { Button } from "@plane/ui";
import { AI_PROVIDERS, AssistantConfiguration, aiService } from "services/ai.service";

type Props = {
  projectId: string;
  editorRef: RefObject<EditorHandle | null>;
  title?: string;
  kind?: "page" | "work item";
};

export const AIAssistant = ({ projectId, editorRef, title, kind = "work item" }: Props) => {
  const { workspaceSlug } = useRouter().query;
  const [content, setContent] = useState<string | null>(null);

  if (typeof workspaceSlug !== "string" || !projectId) return null;

  return (
    <>
      <button
        type="button"
        aria-label="Open AI assistant"
        className="flex items-center gap-1 rounded bg-custom-background-80 px-2 py-1 text-xs hover:bg-custom-background-90"
        onClick={() => {
          const text = editorRef.current?.getText();
          setContent([title, text].filter(Boolean).join("\n\n").trim());
        }}
      >
        <Sparkle className="h-4 w-4" /> AI
      </button>
      {content !== null && (
        <AssistantDialog
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          editorRef={editorRef}
          initialContent={content}
          kind={kind}
          close={() => setContent(null)}
        />
      )}
    </>
  );
};

type DialogProps = Props & { workspaceSlug: string; initialContent: string; close: () => void };

const AssistantDialog = ({ workspaceSlug, projectId, editorRef, initialContent, kind, close }: DialogProps) => {
  const [configuration, setConfiguration] = useState<AssistantConfiguration | null>();
  const [content, setContent] = useState(initialContent);
  const [task, setTask] = useState("");
  const [response, setResponse] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const write =
    kind === "page" ? "Draft a page based on this content." : "Write a clear work item description from this content.";
  const tooLong = content.trim().length > 50000;

  useEffect(() => {
    let cancelled = false;
    aiService
      .assistant(workspaceSlug, projectId)
      .then((result) => {
        if (!cancelled) setConfiguration(result);
      })
      .catch((err) => {
        if (!cancelled) setError(err.response?.data?.error || "Cannot load AI settings. Check your project access.");
      });
    return () => {
      cancelled = true;
    };
  }, [workspaceSlug, projectId]);

  const generate = async (instruction: string) => {
    if (!configuration || busy || tooLong) return;
    setBusy(true);
    setError("");
    setResponse("");
    try {
      const result = await aiService.generate(workspaceSlug, projectId, {
        prompt: content.trim(),
        task: instruction,
        expected: configuration,
      });
      setResponse(result.response);
    } catch (err: any) {
      setError(err.response?.data?.error || err.response?.data?.detail || "Could not generate text. Try again.");
    } finally {
      setBusy(false);
    }
  };

  const append = () => {
    if (editorRef.current?.appendText(response)) close();
    else setError("The editor is unavailable. Copy the preview before closing.");
  };

  return (
    <Dialog open onClose={close} className="relative z-[100]">
      <div className="fixed inset-0 bg-black/30" aria-hidden="true" />
      <div className="fixed inset-0 flex items-center justify-center p-4">
        <Dialog.Panel
          className="max-h-[90vh] w-full max-w-xl space-y-4 overflow-y-auto rounded-xl border border-custom-border-200 bg-custom-background-100 p-5 text-sm text-custom-text-100 shadow-lg"
          onKeyDown={(event: React.KeyboardEvent) => {
            if (event.key !== "Escape") event.stopPropagation();
          }}
        >
          <div className="flex items-center justify-between">
            <Dialog.Title className="flex items-center gap-2 font-medium">
              <Sparkle className="h-4 w-4" /> AI assistant
            </Dialog.Title>
            <button type="button" aria-label="Close assistant" onClick={close}>
              <X className="h-4 w-4" />
            </button>
          </div>
          {configuration === undefined && !error && <p role="status">Loading provider…</p>}
          {configuration === null && (
            <p>
              Set up a{" "}
              <Link className="text-custom-primary-100 underline" to="/profile/preferences/ai">
                personal provider
              </Link>{" "}
              or ask a workspace admin to configure AI in workspace settings.
            </p>
          )}
          {configuration && (
            <>
              <Dialog.Description className="text-custom-text-200">
                Writing or summarizing sends the text below to {AI_PROVIDERS[configuration.provider]} (
                {configuration.model}) using the {configuration.source} key.
              </Dialog.Description>
              <label className="block">
                Content to send
                <textarea
                  className="mt-1 w-full rounded border border-custom-border-200 bg-transparent p-2"
                  rows={5}
                  value={content}
                  disabled={busy}
                  onChange={(event) => setContent(event.target.value)}
                />
              </label>
              {tooLong && <p role="alert">Shorten the content to 50,000 characters or fewer.</p>}
              <label className="block">
                Writing instructions (optional)
                <textarea
                  rows={2}
                  maxLength={2048}
                  value={task}
                  disabled={busy}
                  placeholder={write}
                  className="mt-1 w-full rounded border border-custom-border-200 bg-transparent p-2"
                  onChange={(event) => setTask(event.target.value)}
                />
              </label>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="primary"
                  disabled={busy || tooLong || !(task.trim() || content.trim())}
                  onClick={() => generate(task.trim() || write)}
                >
                  Write
                </Button>
                <Button
                  type="button"
                  variant="neutral-primary"
                  disabled={busy || tooLong || !content.trim()}
                  onClick={() => generate(`Summarize this ${kind} concisely.`)}
                >
                  Summarize
                </Button>
                {busy && <span role="status">Generating…</span>}
              </div>
              {response && (
                <div className="space-y-3 border-t border-custom-border-200 pt-3">
                  <h3 className="font-medium">Preview</h3>
                  <p className="max-h-52 overflow-y-auto whitespace-pre-wrap break-words" aria-live="polite">
                    {response}
                  </p>
                  <Button type="button" variant="primary" onClick={append}>
                    Append to {kind}
                  </Button>
                </div>
              )}
            </>
          )}
          {error && (
            <p className="text-red-500" role="alert">
              {error}
            </p>
          )}
        </Dialog.Panel>
      </div>
    </Dialog>
  );
};
