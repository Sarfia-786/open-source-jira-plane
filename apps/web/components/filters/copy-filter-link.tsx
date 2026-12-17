import { useState } from "react";
import { Link2 } from "lucide-react";
import type { IIssueDisplayFilterOptions, IIssueFilterOptions } from "@plane/types";
import { copyTextToClipboard } from "helpers/string.helper";
import { presetLink } from "./presets";

export function CopyFilterLink({
  filters,
  display,
}: {
  filters: IIssueFilterOptions;
  display: IIssueDisplayFilterOptions;
}) {
  const [status, setStatus] = useState("");
  const copy = async () => {
    try {
      await copyTextToClipboard(presetLink(window.location.href, filters, display));
      setStatus("Link copied");
    } catch {
      setStatus("Copy failed. Try again");
    }
  };
  return (
    <button
      type="button"
      className="flex items-center gap-1 rounded-md border border-custom-border-200 px-2 py-1 text-xs text-custom-text-300 hover:text-custom-text-200"
      onClick={copy}
      onBlur={() => setStatus("")}
      aria-live="polite"
    >
      <Link2 size={12} /> {status || "Copy filter link"}
    </button>
  );
}
