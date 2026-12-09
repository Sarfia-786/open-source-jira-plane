import { FC, ReactNode, useEffect } from "react";
import { useRouter } from "next/router";
import posthog from "posthog-js";
import { PostHogProvider as PHProvider } from "posthog-js/react";
// mobx store provider
import { IUser } from "@plane/types";
// helpers
import { getUserRole } from "helpers/user.helper";
// constants
import { GROUP_WORKSPACE } from "constants/event-tracker";

export interface IPosthogWrapper {
  children: ReactNode;
  user: IUser | null;
  currentWorkspaceId: string | undefined;
  workspaceRole: number | undefined;
  projectRole: number | undefined;
  posthogAPIKey: string | null;
  posthogHost: string | null;
}

const PostHogProvider: FC<IPosthogWrapper> = (props) => {
  const { children, user, workspaceRole, currentWorkspaceId, projectRole, posthogAPIKey, posthogHost } = props;
  const apiKey = process.env.NEXT_PUBLIC_POSTHOG_ENABLED === "1" ? posthogAPIKey?.trim() : undefined;
  const host = posthogHost?.trim();
  const router = useRouter();

  useEffect(() => {
    if (!apiKey || !host) return;

    posthog.init(apiKey, {
      api_host: host,
      autocapture: false,
      capture_pageview: false,
    });

    const handleRouteChange = () => posthog.capture("$pageview");
    router.events.on("routeChangeComplete", handleRouteChange);
    return () => router.events.off("routeChangeComplete", handleRouteChange);
  }, [apiKey, host, router.events]);

  useEffect(() => {
    if (apiKey && host && user) {
      // Identify sends an event, so you want may want to limit how often you call it
      posthog?.identify(user.email, {
        id: user.id,
        first_name: user.first_name,
        last_name: user.last_name,
        email: user.email,
        use_case: user.use_case,
        workspace_role: workspaceRole ? getUserRole(workspaceRole) : undefined,
        project_role: projectRole ? getUserRole(projectRole) : undefined,
      });
    }
  }, [apiKey, host, user, workspaceRole, projectRole]);

  useEffect(() => {
    if (apiKey && host && currentWorkspaceId && user) {
      posthog.group(GROUP_WORKSPACE, currentWorkspaceId);
    }
  }, [apiKey, host, currentWorkspaceId, user]);

  if (apiKey && host) {
    return <PHProvider client={posthog}>{children}</PHProvider>;
  }
  return <>{children}</>;
};

export default PostHogProvider;
