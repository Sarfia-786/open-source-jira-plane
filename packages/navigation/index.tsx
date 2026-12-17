import { useMemo, type ComponentType, type ReactElement, type ReactNode } from "react";
import { useLocation, useMatches, useNavigate, type RouteObject } from "react-router";
import { destination, pagePath, routeQuery } from "./routes";

export { setQueryParam } from "./routes";
export type { RouteQuery } from "./routes";
export type PageWithLayout = ComponentType & { getLayout?: (page: ReactElement) => ReactNode };
export type PageModule = { default: PageWithLayout };

export function pageRoutes(files: Record<string, () => Promise<PageModule>>): RouteObject[] {
  function route(file: string, path: string): RouteObject {
    return {
      path,
      handle: pagePath(file).pattern,
      lazy: async () => {
        const { default: Page } = await files[file]();
        const element = <Page />;
        return { element: Page.getLayout ? Page.getLayout(element) : element };
      },
    };
  }

  return [
    ...Object.keys(files).map((file) => route(file, pagePath(file).path)),
    route("./pages/404.tsx", "*"),
  ];
}

// The same location feeds page loaders, the persistent layout, and the MobX router store.
export function useRouter() {
  const { pathname, search, hash } = useLocation();
  const match = useMatches().at(-1)!;
  const navigate = useNavigate();
  const params = match.params;
  const pattern = match.handle as string;
  return useMemo(() => ({
    pathname: pattern || pathname,
    asPath: pathname + search + hash,
    query: routeQuery(search, params),
    push: (to: Parameters<typeof destination>[0]) => navigate(destination(to)),
    replace: (to: Parameters<typeof destination>[0]) => navigate(destination(to), { replace: true }),
    back: () => navigate(-1),
    reload: () => window.location.reload(),
  }), [pattern, pathname, search, hash, params, navigate]);
}
