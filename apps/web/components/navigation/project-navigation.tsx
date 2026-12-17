import { KeyboardEvent, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { useRouter } from "@plane/navigation";
import { observer } from "mobx-react-lite";
import { ChevronLeft, ChevronRight, FileText, Inbox, Settings } from "lucide-react";
import { ContrastIcon, DiceIcon, LayersIcon, PhotoFilterIcon } from "@plane/ui";
import { useInbox, useProject, useUser } from "hooks/store";
import { EUserProjectRoles } from "constants/project";

const sections = [
  { key: "issues", label: "Work Items", Icon: LayersIcon },
  { key: "cycles", label: "Cycles", Icon: ContrastIcon, flag: "cycle_view" },
  { key: "modules", label: "Modules", Icon: DiceIcon, flag: "module_view" },
  { key: "views", label: "Views", Icon: PhotoFilterIcon, flag: "issue_views_view" },
  { key: "pages", label: "Pages", Icon: FileText, flag: "page_view" },
  { key: "inbox", label: "Intake", Icon: Inbox, flag: "inbox_view" },
] as const;

// These are links to separate pages. Preserve Tab, Enter and modified clicks.
// Arrow keys move focus without loading a route until the user activates it.
const onSectionKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  const links = Array.from(event.currentTarget.querySelectorAll("a"));
  const index = links.indexOf(event.target as HTMLAnchorElement);
  if (index < 0) return;
  const destinations: Record<string, number> = {
    ArrowLeft: (index + links.length - 1) % links.length,
    ArrowRight: (index + 1) % links.length,
    Home: 0,
    End: links.length - 1,
  };
  const next = destinations[event.key];
  if (next === undefined) return;
  event.preventDefault();
  links[next].focus();
};

const stepStyle =
  "grid w-8 shrink-0 place-items-center text-custom-text-200 hover:bg-custom-background-90 focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-custom-primary-100 disabled:opacity-30";

export const ProjectNavigation = observer(() => {
  const { pathname, query } = useRouter();
  const { workspaceSlug, projectId } = query;
  const { getProjectById } = useProject();
  const { membership } = useUser();
  const { getInboxesByProjectId, getInboxById } = useInbox();
  const strip = useRef<HTMLDivElement>(null);
  const viewport = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const [edges, setEdges] = useState({ left: false, right: false });
  const project = typeof projectId === "string" ? getProjectById(projectId) : null;
  const visible = project && membership.hasPermissionToProject[project.id];
  // Use the route template so detail pages retain their parent section.
  const section = pathname.split("/")[4];
  const active = section === "archived-issues" || section === "draft-issues" ? "issues" : section;
  const inboxId = project?.inbox_view ? getInboxesByProjectId(project.id)?.[0] : undefined;
  const pending = inboxId ? getInboxById(inboxId)?.pending_issue_count : undefined;

  useEffect(() => {
    const container = strip.current;
    const scroller = viewport.current;
    const links = list.current;
    if (!container || !scroller || !links) return;
    const measure = () => {
      // Compare with the full strip so the scroll buttons never cause overflow themselves.
      const overflow = links.scrollWidth > container.clientWidth;
      const left = overflow && scroller.scrollLeft > 1;
      const right = overflow && scroller.scrollLeft + scroller.clientWidth < scroller.scrollWidth - 1;
      setEdges((prev) => (prev.left === left && prev.right === right ? prev : { left, right }));
    };
    const reveal = () => {
      const current = links.querySelector<HTMLElement>("[aria-current]");
      current?.scrollIntoView({ block: "nearest", inline: "nearest" });
      measure();
    };
    const resize = new ResizeObserver(reveal);
    resize.observe(scroller);
    resize.observe(links);
    scroller.addEventListener("scroll", measure);
    reveal();
    return () => {
      resize.disconnect();
      scroller.removeEventListener("scroll", measure);
    };
  }, [active, projectId, visible]);

  if (!project || !visible || typeof workspaceSlug !== "string") return null;
  const base = `/${encodeURIComponent(workspaceSlug)}/projects/${encodeURIComponent(project.id)}`;
  const scroll = (direction: number) => {
    const scroller = viewport.current;
    if (scroller) scroller.scrollBy({ left: direction * scroller.clientWidth * 0.8 });
  };

  return (
    <nav
      aria-label="Project navigation"
      className="flex w-full shrink-0 items-stretch border-b border-custom-border-200 bg-custom-background-100 px-1 md:px-3"
    >
      <div ref={strip} className="flex min-w-0 flex-1">
        {(edges.left || edges.right) && (
          <button
            type="button"
            className={stepStyle}
            aria-label="Scroll project tabs left"
            disabled={!edges.left}
            onClick={() => scroll(-1)}
          >
            <ChevronLeft size={16} aria-hidden />
          </button>
        )}
        <div
          className="min-w-0 flex-1 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
          ref={viewport}
        >
          <div className="flex w-max gap-1" ref={list} onKeyDown={onSectionKeyDown}>
            {sections.map((item) => {
              if ("flag" in item && !project[item.flag]) return null;
              const selected = item.key === active;
              const path = item.key === "inbox" && inboxId ? `inbox/${encodeURIComponent(inboxId)}` : item.key;
              return (
                <Link
                  key={item.key}
                  to={`${base}/${path}`}
                  aria-current={selected ? "page" : undefined}
                  className={`flex h-11 items-center gap-2 whitespace-nowrap border-b-2 px-3 text-sm font-medium focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-custom-primary-100 ${
                    selected
                      ? "border-custom-primary-100 text-custom-primary-100"
                      : "border-transparent text-custom-text-200 hover:border-custom-border-300 hover:text-custom-text-100"
                  }`}
                >
                  <item.Icon className="h-4 w-4 shrink-0" aria-hidden />
                  {item.label}
                  {item.key === "inbox" && !!pending && (
                    <span className="rounded-full bg-custom-primary-100/10 px-1.5 text-xs text-custom-primary-100">
                      <span className="sr-only">Pending requests: </span>
                      {pending}
                    </span>
                  )}
                </Link>
              );
            })}
          </div>
        </div>
        {(edges.left || edges.right) && (
          <button
            type="button"
            className={stepStyle}
            aria-label="Scroll project tabs right"
            disabled={!edges.right}
            onClick={() => scroll(1)}
          >
            <ChevronRight size={16} aria-hidden />
          </button>
        )}
      </div>
      {(membership.currentProjectRole ?? 0) >= EUserProjectRoles.MEMBER && (
        <Link
          to={`${base}/settings`}
          aria-label="Project settings"
          title="Project settings"
          aria-current={section === "settings" ? "page" : undefined}
          className={`${stepStyle} ml-1 ${section === "settings" ? "!text-custom-primary-100" : ""}`}
        >
          <Settings size={16} aria-hidden />
        </Link>
      )}
    </nav>
  );
});
