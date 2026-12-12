import { FC, ReactNode, useEffect } from "react";
import { useNavigation } from "react-router";
import NProgress from "nprogress";
import { observer } from "mobx-react-lite";
import { ThemeProvider } from "next-themes";
// hooks
import { useApplication, useUser, useWorkspace } from "hooks/store";
// constants
import { THEMES } from "constants/themes";
// layouts
import InstanceLayout from "layouts/instance-layout";
// contexts
import { ToastContextProvider } from "contexts/toast.context";
import { SWRConfig } from "swr";
// constants
import { SWR_CONFIG } from "constants/swr-config";
import StoreWrapper from "lib/wrappers/store-wrapper";
import PostHogProvider from "lib/posthog-provider";
import CrispWrapper from "lib/wrappers/crisp-wrapper";

NProgress.configure({ showSpinner: false });

export interface IAppProvider {
  children: ReactNode;
}

export const AppProvider: FC<IAppProvider> = observer((props) => {
  const { children } = props;
  const { state } = useNavigation();
  useEffect(() => {
    if (state === "idle") NProgress.done();
    else NProgress.start();
  }, [state]);
  // store hooks
  const {
    currentUser,
    membership: { currentProjectRole, currentWorkspaceRole },
  } = useUser();
  const { currentWorkspace } = useWorkspace();
  const {
    config: { envConfig },
  } = useApplication();

  return (
    <ThemeProvider themes={THEMES} defaultTheme="system">
      <ToastContextProvider>
        <InstanceLayout>
          <StoreWrapper>
            <CrispWrapper user={currentUser}>
              <PostHogProvider
                user={currentUser}
                currentWorkspaceId= {currentWorkspace?.id}
                workspaceRole={currentWorkspaceRole}
                projectRole={currentProjectRole}
                posthogAPIKey={envConfig?.posthog_api_key || null}
                posthogHost={envConfig?.posthog_host || null}
              >
                <SWRConfig value={SWR_CONFIG}>{children}</SWRConfig>
              </PostHogProvider>
            </CrispWrapper>
          </StoreWrapper>
        </InstanceLayout>
      </ToastContextProvider>
    </ThemeProvider>
  );
});
