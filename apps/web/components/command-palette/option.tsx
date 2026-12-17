import { Command } from "cmdk";
import { Check, ChevronRight } from "lucide-react";
import { ReactNode } from "react";

export type Panel =
  | "main"
  | "settings"
  | "theme"
  | "state"
  | "priority"
  | "assignee"
  | "labels"
  | "cycle"
  | "modules"
  | "estimate"
  | "start"
  | "target"
  | "delete-page"
  | "projects"
  | "workspaces";

export type Menu = {
  panel: Panel;
  open: (panel: Panel) => void;
  close: () => void;
  run: (action: () => unknown) => void;
};

type Props = {
  label: string;
  alias?: string;
  icon?: ReactNode;
  checked?: boolean;
  shortcut?: string;
  more?: boolean;
  onSelect: () => void;
};

export const Option = ({ label, alias = "", icon, checked, shortcut, more, onSelect }: Props) => (
  <Command.Item value={`${label} ${alias}`.trim()} onSelect={onSelect}>
    <span className="flex min-w-0 items-center gap-2 text-custom-text-200">
      {icon}
      <span className="truncate">{label}</span>
    </span>
    {checked && <Check aria-label="Selected" size={15} />}
    {more && <ChevronRight size={15} aria-hidden />}
    {shortcut && <kbd>{shortcut}</kbd>}
  </Command.Item>
);

// Headless UI restores the opener on unmount. Hand off focus after that
// restoration so editing continues in the real form and uses its autosave.
export const focusField = (selector: string) => {
  requestAnimationFrame(() => {
    const field = document.querySelector<HTMLElement>(selector);
    field?.focus();
    if (field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement) field.select();
  });
};
