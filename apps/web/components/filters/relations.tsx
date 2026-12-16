import { useState } from "react";
import { useRouter } from "@plane/navigation";
import useSWR from "swr";
import { X } from "lucide-react";
import { observer } from "mobx-react-lite";
import { FilterHeader, FilterOption } from "components/issues";
import { IssueFiltersService, Relation } from "services/issue_filter.service";

const service = new IssueFiltersService();
const titles = { state: "State", cycle: "Cycle", module: "Module" };

function useOptions(field: Relation) {
  const { workspaceSlug, projectId } = useRouter().query;
  const { data, error } = useSWR(workspaceSlug ? ["issue-filter-options", workspaceSlug, projectId] : null, () =>
    service.fetchOptions(String(workspaceSlug), projectId?.toString())
  );
  const options = data?.[field].map(({ id, name, project__identifier }) => ({
    id,
    title: projectId ? name : `${project__identifier} · ${name}`,
  }));
  return { options, error };
}

type Props = {
  field: Relation;
  values?: string[] | null;
  searchQuery: string;
  onSelect: (id: string) => void;
};

export const RelationFilter = observer(({ field, values, searchQuery, onSelect }: Props) => {
  const [open, setOpen] = useState(true);
  const [expanded, setExpanded] = useState(false);
  const { options, error } = useOptions(field);
  const matches = options?.filter(({ title }) => title.toLowerCase().includes(searchQuery.toLowerCase()));
  return (
    <div className="py-2">
      <FilterHeader
        title={titles[field] + (values?.length ? ` (${values.length})` : "")}
        isPreviewEnabled={open}
        handleIsPreviewEnabled={() => setOpen(!open)}
      />
      {open && (
        <div className="text-xs text-custom-text-300">
          {!matches && (error ? "Could not load options" : "Loading…")}
          {matches?.length === 0 && "No matches"}
          {matches
            ?.slice(0, expanded ? undefined : 5)
            .map(({ id, title }) => (
              <FilterOption key={id} title={title} isChecked={!!values?.includes(id)} onClick={() => onSelect(id)} />
            ))}
          {matches && matches.length > 5 && (
            <button type="button" className="ml-8 text-custom-primary-100" onClick={() => setExpanded(!expanded)}>
              {expanded ? "View less" : "View all"}
            </button>
          )}
        </div>
      )}
    </div>
  );
});

export const AppliedRelations = observer(
  ({ field, values, onRemove }: { field: Relation; values: string[]; onRemove?: (id: string) => void }) => {
    const { options } = useOptions(field);
    const names = new Map(options?.map(({ id, title }) => [id, title]));
    return (
      <>
        {values.map((id) => {
          const name = names.get(id) ?? id.slice(0, 8);
          return (
            <span className="flex items-center gap-1 rounded bg-custom-background-90 px-1 text-xs" key={id}>
              {name}
              {onRemove && (
                <button type="button" aria-label={`Remove ${name}`} onClick={() => onRemove(id)}>
                  <X size={12} />
                </button>
              )}
            </span>
          );
        })}
      </>
    );
  }
);
