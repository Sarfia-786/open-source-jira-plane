import { FC, ReactNode } from "react";
import { Navigate, useLocation } from "react-router";
import { observer } from "mobx-react-lite";
import useSWR from "swr";
// hooks
import { useUser, useWorkspace } from "hooks/store";
// ui
import { Spinner } from "@plane/ui";

export interface IUserAuthWrapper {
  children: ReactNode;
}

export const UserAuthWrapper: FC<IUserAuthWrapper> = observer((props) => {
  const { children } = props;
  // store hooks
  const {
    currentUser,
    currentUserError,
    fetchCurrentUser,
    fetchCurrentUserInstanceAdminStatus,
    fetchCurrentUserSettings,
  } = useUser();
  const { fetchWorkspaces } = useWorkspace();
  // router
  const { pathname, search, hash } = useLocation();
  // fetching user information
  useSWR("CURRENT_USER_DETAILS", () => fetchCurrentUser(), {
    shouldRetryOnError: false,
  });
  // fetching current user instance admin status
  const { error: accessError, mutate: refreshAccess } = useSWR(
    "CURRENT_USER_INSTANCE_ADMIN_STATUS",
    () => fetchCurrentUserInstanceAdminStatus(),
    { revalidateOnFocus: true, shouldRetryOnError: false }
  );
  // fetching user settings
  useSWR("CURRENT_USER_SETTINGS", () => fetchCurrentUserSettings(), {
    shouldRetryOnError: false,
  });
  // fetching all workspaces
  useSWR("USER_WORKSPACES_LIST", () => fetchWorkspaces(), {
    shouldRetryOnError: false,
  });

  if (!currentUser && !currentUserError) {
    return (
      <div className="grid h-screen place-items-center bg-custom-background-100 p-4">
        <div className="flex flex-col items-center gap-3 text-center">
          <Spinner />
        </div>
      </div>
    );
  }

  if (currentUserError) {
    return <Navigate replace to={"/?next_path=" + encodeURIComponent(pathname + search + hash)} />;
  }

  if (accessError && pathname.startsWith("/god-mode")) {
    return (
      <div role="alert" className="p-6 text-sm">
        Unable to verify instance permissions.{" "}
        <button className="underline" type="button" onClick={() => void refreshAccess()}>
          Try again
        </button>
      </div>
    );
  }

  return <>{children}</>;
});
