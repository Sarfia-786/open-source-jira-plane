import { Command } from "cmdk";
import { isMatch } from "date-fns";
import { observer } from "mobx-react-lite";
import { TIssue } from "@plane/types";
import { ISSUE_PRIORITIES } from "constants/issue";
import { copyTextToClipboard } from "helpers/string.helper";
import {
  useApplication,
  useCycle,
  useEstimate,
  useIssueDetail,
  useLabel,
  useMember,
  useModule,
  useProjectState,
} from "hooks/store";
import { issueCommands } from "../../use-issue-command";
import { CommandContext } from "../../context";
import { focusField, Menu, Option, Panel } from "../../option";

type Props = {
  issue: TIssue;
  project: NonNullable<CommandContext["project"]>;
  menu: Menu;
  context: CommandContext;
  term: string;
};

const toggle = (values: string[], key: string) =>
  values.includes(key) ? values.filter((value) => value !== key) : [...values, key];

export const CommandPaletteIssueActions = observer(({ issue, project, menu, context, term }: Props) => {
  const detail = useIssueDetail();
  const { commandPalette } = useApplication();
  const { projectStates } = useProjectState();
  const { project: members } = useMember();
  const { projectLabels } = useLabel();
  const cycles = useCycle();
  const modules = useModule();
  const estimate = useEstimate();
  const { workspace, canEdit, peek, currentUser } = context;
  const { id } = issue;
  const { panel, run, open } = menu;
  const args = [workspace, project.id, id] as const;
  const update = (data: Partial<TIssue>) => run(() => detail.updateIssue(...args, data));
  const editable = canEdit && !issue.archived_at && !issue.is_draft;
  const assignees = issue.assignee_ids ?? [];
  const labels = issue.label_ids ?? [];
  const moduleIds = issue.module_ids ?? [];
  const cycleId = issue.cycle_id;
  const completed = cycles.currentProjectCompletedCycleIds ?? [];
  const cycleEnabled = project.cycle_view && (!cycleId || !completed.includes(cycleId));
  const points = estimate.areEstimatesEnabledForCurrentProject ? estimate.activeEstimateDetails?.points : undefined;

  if (editable)
    switch (panel) {
      case "state":
        return (
          <>
            {projectStates?.map((state) => (
              <Option
                key={state.id}
                alias={state.id}
                label={state.name}
                checked={issue.state_id === state.id}
                onSelect={() => update({ state_id: state.id })}
              />
            ))}
          </>
        );
      case "priority":
        return (
          <>
            {ISSUE_PRIORITIES.map((priority) => (
              <Option
                key={priority.key}
                label={priority.title ?? "None"}
                checked={issue.priority === priority.key}
                onSelect={() => update({ priority: priority.key })}
              />
            ))}
          </>
        );
      case "assignee":
        return (
          <>
            {members.projectMemberIds?.map((uid) => {
              const user = members.getProjectMemberDetails(uid)?.member;
              return (
                user && (
                  <Option
                    key={uid}
                    alias={`${user.first_name} ${user.last_name} ${uid}`}
                    label={user.display_name}
                    checked={assignees.includes(uid)}
                    onSelect={() => update({ assignee_ids: toggle(assignees, uid) })}
                  />
                )
              );
            })}
            {!!assignees.length && <Option label="Clear assignees" onSelect={() => update({ assignee_ids: [] })} />}
          </>
        );
      case "labels":
        return (
          <>
            {projectLabels?.map((label) => (
              <Option
                key={label.id}
                alias={label.id}
                label={label.name}
                checked={labels.includes(label.id)}
                onSelect={() => update({ label_ids: toggle(labels, label.id) })}
              />
            ))}
            {!!labels.length && <Option label="Clear labels" onSelect={() => update({ label_ids: [] })} />}
          </>
        );
      case "cycle":
        return cycleEnabled ? (
          <>
            {cycles.currentProjectCycleIds
              ?.filter((cid) => !completed.includes(cid))
              .map((cid) => {
                const cycle = cycles.getCycleById(cid);
                return (
                  cycle && (
                    <Option
                      key={cid}
                      alias={cid}
                      label={cycle.name}
                      checked={cid === cycleId}
                      onSelect={() =>
                        run(() =>
                          cid === cycleId ? undefined : detail.addIssueToCycle(workspace, project.id, cid, [id])
                        )
                      }
                    />
                  )
                );
              })}
            {cycleId && (
              <Option
                label="Remove from cycle"
                onSelect={() => run(() => detail.removeIssueFromCycle(workspace, project.id, cycleId, id))}
              />
            )}
          </>
        ) : null;
      case "modules":
        return project.module_view ? (
          <>
            {modules.projectModuleIds?.map((mid) => {
              const item = modules.getModuleById(mid);
              const selected = moduleIds.includes(mid);
              return (
                item && (
                  <Option
                    key={mid}
                    alias={mid}
                    label={item.name}
                    checked={selected}
                    onSelect={() =>
                      run(() =>
                        selected
                          ? detail.removeModulesFromIssue(...args, [mid])
                          : detail.addModulesToIssue(...args, [mid])
                      )
                    }
                  />
                )
              );
            })}
          </>
        ) : null;
      case "estimate":
        if (!points) return null;
        return (
          <>
            {points.map((point) => (
              <Option
                key={point.id}
                label={point.value}
                checked={issue.estimate_point === point.key}
                onSelect={() => update({ estimate_point: point.key })}
              />
            ))}
            <Option label="Clear estimate" onSelect={() => update({ estimate_point: null })} />
          </>
        );
      case "start":
      case "target": {
        const start = panel === "start";
        const field = start ? "start_date" : "target_date";
        const date = term.trim();
        const valid = /^\d{4}-\d{2}-\d{2}$/.test(date) && isMatch(date, "yyyy-MM-dd");
        const ordered = start
          ? !issue.target_date || date <= issue.target_date
          : !issue.start_date || date >= issue.start_date;
        return (
          <>
            {valid && ordered ? (
              <Option label={`Set date to ${date}`} onSelect={() => update({ [field]: date })} />
            ) : (
              <p role="status" className="p-2 text-sm">
                {valid ? "Start date must be on or before due date." : "Enter a date as YYYY-MM-DD."}
              </p>
            )}
            {!date && issue[field] && <Option label="Clear date" onSelect={() => update({ [field]: null })} />}
          </>
        );
      }
    }
  if (panel !== "main") return null;
  const issueKey = `${project.identifier}-${issue.sequence_id}`;
  const field = `[data-command-issue="${CSS.escape(id)}"]`;
  const subscribed = detail.subscription.getSubscriptionByIssueId(id)?.subscribed;
  const picker = (label: string, target: Panel) => <Option label={label} more onSelect={() => open(target)} />;
  return (
    <Command.Group heading={issueKey}>
      {editable && (
        <>
          <Option
            label="Rename issue"
            alias="edit issue title"
            onSelect={() => run(() => focusField(`${field} textarea`))}
          />
          <Option
            label="Edit issue description"
            onSelect={() => run(() => focusField(`${field} [contenteditable="true"]`))}
          />
          {picker("Change state", "state")}
          {picker("Change priority", "priority")}
          {picker("Change assignees", "assignee")}
          {currentUser && !assignees.includes(currentUser.id) && (
            <Option label="Assign to me" onSelect={() => update({ assignee_ids: [...assignees, currentUser.id] })} />
          )}
          {picker("Change labels", "labels")}
          {picker("Change start date", "start")}
          {picker("Change due date", "target")}
          {cycleEnabled && picker("Change cycle", "cycle")}
          {project.module_view && picker("Change modules", "modules")}
          {!!points?.length && picker("Change estimate", "estimate")}
          {issueCommands.map((label) => {
            const action = commandPalette.issueActions.get(`${id}:${label}`);
            return action && <Option key={label} label={label} onSelect={() => run(action)} />;
          })}
          {!peek && (
            <>
              <Option label="Change parent issue" onSelect={() => run(() => detail.toggleParentIssueModal(true))} />
              {issue.parent_id && <Option label="Remove parent issue" onSelect={() => update({ parent_id: null })} />}
              {(
                [
                  ["relates_to", "Add related issue"],
                  ["blocking", "Add blocking relation"],
                  ["blocked_by", "Add blocked by relation"],
                  ["duplicate", "Mark as duplicate of issue"],
                ] as const
              ).map(
                ([key, label]) =>
                  detail.relation.getRelationByIssueIdRelationType(id, key) && (
                    <Option key={key} label={label} onSelect={() => run(() => detail.toggleRelationModal(key))} />
                  )
              )}
            </>
          )}
        </>
      )}
      <Option label="Copy issue ID" alias="identifier" onSelect={() => run(() => copyTextToClipboard(issueKey))} />
      <Option
        label="Copy issue link"
        alias="url"
        onSelect={() =>
          run(() => copyTextToClipboard(`${window.location.origin}/${workspace}/projects/${project.id}/issues/${id}`))
        }
      />
      {!peek && (
        <Option
          label={subscribed ? "Unsubscribe from issue" : "Subscribe to issue"}
          onSelect={() =>
            run(() => (subscribed ? detail.removeSubscription(...args) : detail.createSubscription(...args)))
          }
        />
      )}
      {editable && (
        <Option
          label="Delete issue"
          more
          onSelect={() =>
            run(() => (peek ? detail.toggleDeleteIssueModal(true) : commandPalette.toggleDeleteIssueModal(true)))
          }
        />
      )}
    </Command.Group>
  );
});
