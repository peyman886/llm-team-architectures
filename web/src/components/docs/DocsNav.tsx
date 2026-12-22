import Link from "next/link";
import { DOC_PAGES } from "@/lib/docPages";

/** Table of contents of the documentation, shown in the sidebar while a documentation page is open. */
export function DocsNav({ pathname }: { pathname: string }) {
  const groups = [...new Set(DOC_PAGES.map((p) => p.group))];
  return (
    <div className="flex flex-col gap-4">
      {groups.map((group) => (
        <div key={group}>
          <p className="mb-0.5 px-2.5 text-[13px] font-bold">{group}</p>
          <ul>
            {DOC_PAGES.filter((p) => p.group === group).map((p) => {
              const href = p.slug ? `/docs/${p.slug}/` : "/docs/";
              return (
                <li key={p.slug}>
                  <Link
                    href={href}
                    aria-current={pathname === href ? "page" : undefined}
                    className="block rounded-[7px] px-2.5 py-[3px] text-[13.5px] text-muted transition-colors hover:bg-active hover:text-ink aria-[current=page]:bg-active aria-[current=page]:font-medium aria-[current=page]:text-ink"
                  >
                    {p.title}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </div>
  );
}
