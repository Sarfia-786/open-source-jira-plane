import "lib/tracking";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, Outlet, ScrollRestoration } from "react-router";
import { RouterProvider } from "react-router/dom";
import { pageRoutes, type PageModule } from "@plane/navigation";
import { StoreProvider } from "contexts/store-context";
import { AppProvider } from "lib/app-provider";
import ErrorPage from "lib/error-page";
import { ToastContextProvider } from "contexts/toast.context";
import { reportError } from "../telemetry";
import "styles/globals.css";
import "styles/command-pallette.css";
import "styles/nprogress.css";
import "styles/react-datepicker.css";

function Shell() {
  return (
    <StoreProvider>
      <AppProvider>
        <Outlet />
        <ScrollRestoration />
      </AppProvider>
    </StoreProvider>
  );
}

const router = createBrowserRouter([{
  Component: Shell,
  errorElement: <ToastContextProvider><ErrorPage /></ToastContextProvider>,
  hydrateFallbackElement: <div role="status">Loading…</div>,
  children: pageRoutes(import.meta.glob<PageModule>("./pages/**/*.tsx")),
}]);

createRoot(document.getElementById("root")!).render(<RouterProvider router={router} onError={reportError} />);
