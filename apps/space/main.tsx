import { createRoot } from "react-dom/client";
import { createBrowserRouter, Outlet, ScrollRestoration } from "react-router";
import { RouterProvider } from "react-router/dom";
import { ThemeProvider } from "next-themes";
import { pageRoutes, type PageModule } from "@plane/navigation";
import { ToastContextProvider } from "contexts/toast.context";
import { MobxStoreProvider } from "lib/mobx/store-provider";
import MobxStoreInit from "lib/mobx/store-init";
import { reportError } from "../telemetry";
import "styles/globals.css";

function Shell() {
  return (
    <MobxStoreProvider>
      <MobxStoreInit />
      <ToastContextProvider>
        <ThemeProvider themes={["light", "dark"]} defaultTheme="system" enableSystem>
          <Outlet />
          <ScrollRestoration />
        </ThemeProvider>
      </ToastContextProvider>
    </MobxStoreProvider>
  );
}

const router = createBrowserRouter([{
  Component: Shell,
  errorElement: <p role="alert">Unable to load this page. <button onClick={() => location.reload()}>Retry</button></p>,
  hydrateFallbackElement: <div role="status">Loading…</div>,
  children: pageRoutes(import.meta.glob<PageModule>("./pages/**/*.tsx")),
}], { basename: import.meta.env.BASE_URL });

createRoot(document.getElementById("root")!).render(<RouterProvider router={router} onError={reportError} />);
