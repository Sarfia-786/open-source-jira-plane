import { useEffect, ReactNode, FC } from "react";
// hooks
import { IUser } from "@plane/types";

declare global {
  interface Window {
    $crisp?: unknown[][];
    CRISP_WEBSITE_ID?: string;
  }
}

export interface ICrispWrapper {
  children: ReactNode;
  user: IUser | null;
}

const CrispWrapper: FC<ICrispWrapper> = (props) => {
  const { children, user } = props;
  const websiteId = import.meta.env.NEXT_PUBLIC_CRISP_ID?.trim();
  const email = user?.email;

  useEffect(() => {
    if (!websiteId || !email) return;

    if (!window.$crisp) {
      window.$crisp = [];
      window.CRISP_WEBSITE_ID = websiteId;
      window.$crisp.push(["do", "chat:hide"], ["do", "chat:close"]);
      const script = document.createElement("script");
      script.src = "https://client.crisp.chat/l.js";
      script.async = true;
      document.head.appendChild(script);
    }

    window.$crisp.push(["set", "user:email", [email]]);
  }, [websiteId, email]);

  return <>{children}</>;
};

export default CrispWrapper;
