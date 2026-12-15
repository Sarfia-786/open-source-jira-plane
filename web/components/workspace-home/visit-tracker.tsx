import { useEffect } from "react";
import { observer } from "mobx-react-lite";
import { useRouter } from "next/router";
import { useSWRConfig } from "swr";
import { useIssueDetail, useUser } from "hooks/store";
import { homeKey, homeService } from "services/workspace-home.service";
import { visitTarget } from "helpers/workspace-home.helper";

export const VisitTracker = observer(() => {
  const { isReady, pathname, query } = useRouter();
  const { mutate } = useSWRConfig();
  const { peekIssue } = useIssueDetail();
  const { currentUser } = useUser();
  const userId = currentUser?.id;
  const slug = query.workspaceSlug;
  const target = visitTarget(pathname, query, peekIssue);
  const kind = target?.kind;
  const id = target?.entity_id;

  useEffect(() => {
    if (!isReady || typeof slug !== "string" || !userId || !kind || !id) return;
    homeService
      .visit(slug, { kind, entity_id: id })
      .then(() => mutate(homeKey({ slug, userId }, "recent-visits")))
      .catch(() => {
        // Navigation remains available if a target was deleted or access changed.
      });
  }, [id, isReady, kind, mutate, slug, userId]);

  return null;
});
