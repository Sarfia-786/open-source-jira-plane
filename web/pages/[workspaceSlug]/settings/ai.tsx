import { ReactElement } from "react";
import { useRouter } from "next/router";
import { observer } from "mobx-react-lite";
import { AIProviderSettings } from "components/core/ai-provider-settings";
import { WorkspaceSettingHeader } from "components/headers";
import { EUserWorkspaceRoles } from "constants/workspace";
import { useUser } from "hooks/store";
import { AppLayout } from "layouts/app-layout";
import { WorkspaceSettingLayout } from "layouts/settings-layout";
import { NextPageWithLayout } from "lib/types";

const WorkspaceAIPage: NextPageWithLayout = observer(() => {
  const { workspaceSlug } = useRouter().query;
  const {
    membership: { currentWorkspaceRole },
  } = useUser();

  return (
    <section className="w-full overflow-y-auto py-8 pr-9">
      {typeof workspaceSlug === "string" && currentWorkspaceRole === EUserWorkspaceRoles.ADMIN ? (
        <AIProviderSettings workspaceSlug={workspaceSlug} />
      ) : (
        <p className="text-sm text-custom-text-200">Only workspace admins can manage this AI provider.</p>
      )}
    </section>
  );
});

WorkspaceAIPage.getLayout = (page: ReactElement) => (
  <AppLayout header={<WorkspaceSettingHeader title="AI assistant" />}>
    <WorkspaceSettingLayout>{page}</WorkspaceSettingLayout>
  </AppLayout>
);

export default WorkspaceAIPage;
