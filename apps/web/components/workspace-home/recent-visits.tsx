import { History } from "lucide-react";
import { Link } from "react-router";
import { HomeScope, homeService } from "services/workspace-home.service";
import { calculateTimeAgo } from "helpers/date-time.helper";
import { visitHref } from "helpers/workspace-home.helper";
import { Actions, listStyle, useItems, Widget } from "./widget";

export function RecentVisits(scope: HomeScope) {
  const { items, run, remove, status } = useItems(scope, "recent-visits");
  const clear = () => {
    if (window.confirm("Clear your recent visits in this workspace?"))
      void run(() => homeService.clearVisits(scope.slug));
  };
  return (
    <Widget
      title="Recent visits"
      icon={<History size={17} />}
      status={status}
      action={
        items.length > 0 && (
          <button
            type="button"
            className="text-xs text-custom-text-300 hover:text-custom-text-100"
            disabled={status.pending}
            onClick={clear}
          >
            Clear history
          </button>
        )
      }
      empty={!items.length ? "Projects, issues and pages you open will appear here." : undefined}
    >
      <ul className={listStyle}>
        {items.map((visit) => (
          <li key={visit.id} className="flex items-center gap-2 py-2">
            <Link to={visitHref(scope.slug, visit)} className="min-w-0 flex-1 hover:text-custom-primary-100">
              <span className="block truncate text-sm font-medium">{visit.name || "Untitled"}</span>
              <span className="block truncate text-xs text-custom-text-300">
                <span className="capitalize">{visit.kind}</span>
                {visit.identifier && ` · ${visit.identifier}${visit.sequence_id ? `-${visit.sequence_id}` : ""}`}
              </span>
            </Link>
            <time className="text-xs text-custom-text-300" dateTime={visit.updated_at}>
              {calculateTimeAgo(visit.updated_at)}
            </time>
            <Actions name={visit.name} remove={() => remove(visit.id, "Remove this visit from your history?")} />
          </li>
        ))}
      </ul>
    </Widget>
  );
}
