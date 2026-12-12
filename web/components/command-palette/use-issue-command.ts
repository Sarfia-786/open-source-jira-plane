import { useEffect, useRef } from "react";
import { runInAction } from "mobx";
import { useApplication } from "hooks/store";

export const issueCommands = [
  "Create sub-issue",
  "Add existing sub-issue",
  "Add issue link",
  "Add comment",
  "Attach file",
] as const;

// The detail view and the peek can coexist. Only offer actions owned by a
// mounted form for the target issue, preserving that form's local state.
export const useIssueCommand = (issueId: string, name: (typeof issueCommands)[number], action?: () => void) => {
  const {
    commandPalette: { issueActions },
  } = useApplication();
  const latest = useRef(action);
  useEffect(() => {
    latest.current = action;
  }, [action]);
  const enabled = !!action;
  useEffect(() => {
    if (!enabled) return;
    const key = `${issueId}:${name}`;
    const invoke = () => latest.current?.();
    runInAction(() => issueActions.set(key, invoke));
    return () => {
      runInAction(() => {
        if (issueActions.get(key) === invoke) issueActions.delete(key);
      });
    };
  }, [issueActions, issueId, name, enabled]);
};
