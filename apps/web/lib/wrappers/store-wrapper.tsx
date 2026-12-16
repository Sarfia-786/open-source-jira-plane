import { ReactNode, useEffect, useState, FC } from "react";
import { useRouter } from "@plane/navigation";
import { observer } from "mobx-react-lite";
import useSWR from "swr";
import { useTheme } from "next-themes";
// hooks
import { useApplication, useUser } from "hooks/store";
// helpers
import { applyTheme, unsetCustomCssVariables } from "helpers/theme.helper";

interface IStoreWrapper {
  children: ReactNode;
}

const StoreWrapper: FC<IStoreWrapper> = observer((props) => {
  const { children } = props;
  // states
  const [dom, setDom] = useState<any>();
  // router
  const router = useRouter();
  // store hooks
  const {
    config: { fetchAppConfig },
    theme,
    router: { setQuery },
  } = useApplication();
  const { currentUser } = useUser();
  // fetching application Config
  useSWR("APP_CONFIG", () => fetchAppConfig(), { revalidateIfStale: false, revalidateOnFocus: false });
  // theme
  const { setTheme } = useTheme();

  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 768px)");
    const syncViewport = () => theme.setSidebarViewport(!desktop.matches);
    syncViewport();
    desktop.addEventListener("change", syncViewport);
    return () => desktop.removeEventListener("change", syncViewport);
  }, [theme]);

  useEffect(() => {
    if (theme.isMobileSidebar) theme.toggleSidebar(true);
  }, [router.asPath, theme]);

  /**
   * Setting up the theme of the user by fetching it from local storage
   */
  useEffect(() => {
    if (!currentUser) return;
    if (window) setDom(window.document?.querySelector<HTMLElement>("[data-theme='custom']"));

    setTheme(currentUser?.theme?.theme || "system");
    if (currentUser?.theme?.theme === "custom" && dom) applyTheme(currentUser?.theme?.palette, false);
    else unsetCustomCssVariables();
  }, [currentUser, setTheme, dom]);

  useEffect(() => {
    if (!router.query) return;

    setQuery(router.query);
  }, [router.query, setQuery]);

  return <>{children}</>;
});

export default StoreWrapper;
