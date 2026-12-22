"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { DocsNav } from "@/components/docs/DocsNav";
import { Mark } from "./Mark";
import { NAV, isActive } from "./nav";
import { ThemeToggle } from "./ThemeToggle";

/** Side navigation on wide screens, a compact top bar on phones. */
export function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const inDocs = isActive(pathname, "/docs/");
  const links = NAV.map(({ href, label, icon: Icon }) => (
    <Link
      key={href}
      href={href}
      aria-current={isActive(pathname, href) ? "page" : undefined}
      className="flex h-9 shrink-0 items-center gap-2.5 rounded-[8px] px-2 md:px-2.5 text-muted transition-colors hover:bg-active hover:text-ink aria-[current=page]:bg-active aria-[current=page]:font-medium aria-[current=page]:text-ink"
    >
      <Icon size={17} strokeWidth={1.7} aria-hidden="true" className="max-md:hidden" />
      {label}
    </Link>
  ));
  return (
    <div className="min-h-screen md:flex">
      <aside className="sticky top-0 hidden h-screen w-[222px] shrink-0 flex-col px-4 py-5 md:flex">
        <Link href="/" className="flex items-center gap-3 px-2 text-[16px] font-bold">
          <Mark />
          تیم‌های عامل
        </Link>
        <nav aria-label="بخش‌ها" className="mt-6 flex flex-col gap-0.5">
          {links}
        </nav>
        <div className="mt-5 min-h-0 flex-1 overflow-y-auto">{inDocs && <DocsNav pathname={pathname} />}</div>
        <div className="mt-3 flex flex-col gap-2">
          <ThemeToggle />
          <p className="px-2.5 text-[12.5px] leading-6 text-muted">
            تمرین چهارم سامانه‌های چندعاملی
            <br />
            پیمان ناصری
          </p>
        </div>
      </aside>
      <header className="sticky top-0 z-10 flex items-center justify-between gap-1 border-b border-border bg-ground px-3 py-2 md:hidden">
        {links}
        <ThemeToggle />
      </header>
      <main className="min-w-0 flex-1 px-[17px] py-6 md:py-8 md:pe-8 md:ps-4">
        <div className="mx-auto max-w-[1240px]">
          {inDocs && (
            <details className="sheet mb-4 p-3 md:hidden">
              <summary className="cursor-pointer font-medium">فهرست مستندات</summary>
              <div className="mt-3">
                <DocsNav pathname={pathname} />
              </div>
            </details>
          )}
          {children}
        </div>
      </main>
    </div>
  );
}
