import { useParams } from "react-router";
import { observer } from "mobx-react-lite";
import useSWR from "swr";
import ProjectLayout from "layouts/project-layout";
import { ProjectDetailsView } from "components/views/project-details";
import { useMobxStore } from "lib/mobx/store-provider";
import { SITE_TITLE } from "constants/seo";

const WorkspaceProjectPage = observer(() => {
  const { workspace_slug, project_slug } = useParams();
  const { project } = useMobxStore();

  // Board filters are handled in ProjectDetailsView. Fetch settings once per project.
  useSWR(workspace_slug && project_slug ? ["settings", workspace_slug, project_slug] : null,
    ([, workspace, slug]) => project.fetchProjectSettings(workspace, slug),
    { revalidateOnFocus: false }
  );

  return (
    <ProjectLayout>
      <title>{project.project?.name || SITE_TITLE}</title>
      <ProjectDetailsView />
    </ProjectLayout>
  );
});

export default WorkspaceProjectPage;
