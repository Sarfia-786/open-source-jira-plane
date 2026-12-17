import { ReactNode, useState } from "react";
import { ArrowDown, ArrowUp, SlidersHorizontal } from "lucide-react";
import useSWR from "swr";
import { Button, Spinner } from "@plane/ui";
import { HomeScope, HomeWidget, homeKey, homeService } from "services/workspace-home.service";
import { QuickLinks } from "./quick-links";
import { RecentVisits } from "./recent-visits";
import { Stickies } from "./stickies";
import { Drafts } from "./drafts";
import { iconStyle } from "./widget";

const labels: Record<HomeWidget, string> = {
  "quick-links": "Quick links",
  "recent-visits": "Recent visits",
  stickies: "Sticky notes",
  drafts: "Drafts",
  overview: "Project overview",
};

function Customize({
  initial,
  save,
  cancel,
}: {
  initial: HomeWidget[];
  save: (keys: HomeWidget[]) => Promise<void>;
  cancel: () => void;
}) {
  const [visible, setVisible] = useState(initial);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(false);
  const hidden = (Object.keys(labels) as HomeWidget[]).filter((key) => !visible.includes(key));
  const move = (i: number, step: number) => {
    const next = [...visible];
    [next[i], next[i + step]] = [next[i + step], next[i]];
    setVisible(next);
  };
  return (
    <fieldset
      className="mb-5 rounded-xl border border-custom-border-200 bg-custom-background-100 p-4"
      disabled={pending}
    >
      <legend className="px-1 text-sm font-medium">Choose and arrange widgets</legend>
      {[...visible, ...hidden].map((key, index) => (
        <div className="flex h-9 items-center justify-between gap-2 text-sm" key={key}>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={visible.includes(key)}
              onChange={(e) =>
                setVisible(e.target.checked ? [...visible, key] : visible.filter((item) => item !== key))
              }
            />
            {labels[key]}
          </label>
          {visible.includes(key) && (
            <div className="flex items-center">
              <button
                type="button"
                className={iconStyle}
                aria-label={`Move ${labels[key]} up`}
                disabled={index === 0}
                onClick={() => move(index, -1)}
              >
                <ArrowUp size={15} />
              </button>
              <button
                type="button"
                className={iconStyle}
                aria-label={`Move ${labels[key]} down`}
                disabled={index === visible.length - 1}
                onClick={() => move(index, 1)}
              >
                <ArrowDown size={15} />
              </button>
            </div>
          )}
        </div>
      ))}
      {error && (
        <p role="alert" className="text-xs text-red-500">
          Could not save your layout. Please try again.
        </p>
      )}
      <div className="mt-3 flex justify-end gap-2">
        <Button type="button" variant="neutral-primary" onClick={cancel}>
          Cancel
        </Button>
        <Button
          type="button"
          variant="primary"
          loading={pending}
          onClick={async () => {
            setPending(true);
            try {
              await save(visible);
            } catch {
              setPending(false);
              setError(true);
            }
          }}
        >
          Save layout
        </Button>
      </div>
    </fieldset>
  );
}

export function WorkspaceHome({
  scope,
  greeting,
  overview,
}: {
  scope: HomeScope;
  greeting: ReactNode;
  overview: ReactNode;
}) {
  const [customize, setCustomize] = useState(false);
  const { data, error, mutate } = useSWR(homeKey(scope, "home"), () => homeService.settings(scope.slug), {
    revalidateOnMount: true,
    shouldRetryOnError: false,
  });
  if (error)
    return (
      <div role="alert" className="p-5 text-sm">
        Could not load your Home.{" "}
        <button type="button" className="underline" onClick={() => void mutate()}>
          Retry
        </button>
      </div>
    );
  if (!data) return <Spinner />;
  const widgets: Record<HomeWidget, ReactNode> = {
    "quick-links": <QuickLinks {...scope} />,
    "recent-visits": <RecentVisits {...scope} />,
    stickies: <Stickies {...scope} />,
    drafts: <Drafts scope={scope} settings={data} />,
    overview: (
      <div className="col-span-full min-w-0">
        <h2 className="mb-3 text-base font-semibold">Project overview</h2>
        {overview}
      </div>
    ),
  };
  const save = async (keys: HomeWidget[]) => {
    await homeService.setWidgets(scope.slug, keys);
    await mutate({ ...data, widgets: keys }, { revalidate: false });
    setCustomize(false);
  };

  return (
    <div className="mx-auto max-w-screen-2xl">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        {greeting}
        <Button
          type="button"
          variant="neutral-primary"
          prependIcon={<SlidersHorizontal size={14} />}
          onClick={() => setCustomize(!customize)}
          aria-expanded={customize}
        >
          Customize Home
        </Button>
      </div>
      {customize && <Customize initial={data.widgets} save={save} cancel={() => setCustomize(false)} />}
      {!data.widgets.length && !customize && (
        <p className="py-12 text-center text-sm text-custom-text-300">
          Choose Customize Home to show your widgets again.
        </p>
      )}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {data.widgets.map((key) => (
          <div key={key} className={key === "overview" ? "col-span-full min-w-0" : "min-w-0"}>
            {widgets[key]}
          </div>
        ))}
      </div>
    </div>
  );
}
