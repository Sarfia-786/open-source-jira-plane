import React from "react";
import { Link } from "react-router";
import { useRouter } from "@plane/navigation";
import { observer } from "mobx-react-lite";
// hooks
import { useUser } from "hooks/store";
// layouts
import DefaultLayout from "layouts/default-layout";
// images
import ProjectNotAuthorizedImg from "/auth/project-not-authorized.svg?url";
import WorkspaceNotAuthorizedImg from "/auth/workspace-not-authorized.svg?url";

type Props = {
  actionButton?: React.ReactNode;
  type: "project" | "workspace";
};

export const NotAuthorizedView: React.FC<Props> = observer((props) => {
  const { actionButton, type } = props;
  const { currentUser } = useUser();
  const { query } = useRouter();
  const { next_path } = query;

  return (
    <DefaultLayout>
      <div className="flex h-full w-full flex-col items-center justify-center gap-y-5 bg-custom-background-100 text-center">
        <div className="h-44 w-72">
          <img
            src={type === "project" ? ProjectNotAuthorizedImg : WorkspaceNotAuthorizedImg}
            height="176"
            width="288"
            alt="ProjectSettingImg"
          />
        </div>
        <h1 className="text-xl font-medium text-custom-text-100">Oops! You are not authorized to view this page</h1>

        <div className="w-full max-w-md text-base text-custom-text-200">
          {currentUser ? (
            <p>
              You have signed in as {currentUser.email}. <br />
              <Link to={`/?next_path=${encodeURIComponent(next_path?.toString() || "/")}`}>
                <span className="font-medium text-custom-text-100">Sign in</span>
              </Link>{" "}
              with different account that has access to this page.
            </p>
          ) : (
            <p>
              You need to{" "}
              <Link to={`/?next_path=${encodeURIComponent(next_path?.toString() || "/")}`}>
                <span className="font-medium text-custom-text-100">Sign in</span>
              </Link>{" "}
              with an account that has access to this page.
            </p>
          )}
        </div>

        {actionButton}
      </div>
    </DefaultLayout>
  );
});
