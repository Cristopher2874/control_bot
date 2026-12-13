import { type ActiveModule } from "@/lib/api";
import { navigate, usePath } from "@/lib/router";
import { cn } from "@/lib/utils";
import { activeModules } from "@/modules/registry";
import { useFetch } from "@/modules/useFetch";
import { TodayPage } from "@/pages/TodayPage";

export function App() {
  const path = usePath();
  const { data, error } = useFetch<ActiveModule[]>("/modules");
  const modules = data ? activeModules(data) : [];
  const links = [
    { path: "/", label: "today" },
    ...modules.flatMap((m) => (m.path && m.Page ? [{ path: m.path, label: m.label }] : [])),
  ];
  const page = modules.find((m) => m.path === path);

  return (
    <div className="min-h-screen">
      <header className="mx-auto flex max-w-[1120px] items-baseline justify-between gap-6 px-5 py-6">
        <a
          href="/"
          onClick={(e) => (e.preventDefault(), navigate("/"))}
          className="text-heading tracking-tight"
        >
          command center
        </a>
        <nav className="flex gap-5 text-sm">
          {links.map((l) => (
            <a
              key={l.path}
              href={l.path}
              onClick={(e) => (e.preventDefault(), navigate(l.path))}
              className={cn(
                "text-muted-foreground transition-colors hover:text-heading",
                path === l.path && "text-heading",
              )}
            >
              {l.label}
            </a>
          ))}
        </nav>
      </header>
      <main className="mx-auto max-w-[680px] px-5 pb-16">
        {error && <p className="text-sm text-destructive">Can't reach the API: {error}</p>}
        {data && (page?.Page ? <page.Page /> : <TodayPage modules={modules} />)}
      </main>
    </div>
  );
}
