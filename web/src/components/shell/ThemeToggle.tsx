"use client";

import { Moon, Sun } from "lucide-react";

/** Light is the default. The choice is kept in localStorage and applied before paint (see layout.tsx). */
export function ThemeToggle() {
  function toggle() {
    const root = document.documentElement;
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = next;
    localStorage.setItem("theme", next);
  }
  return (
    <button
      type="button"
      onClick={toggle}
      className="flex h-9 items-center gap-2.5 rounded-[8px] px-2.5 text-muted transition-colors hover:bg-active hover:text-ink"
      aria-label="تغییر پوستهٔ روشن و تیره"
    >
      <Moon size={17} strokeWidth={1.7} aria-hidden="true" className="dark:hidden" />
      <Sun size={17} strokeWidth={1.7} aria-hidden="true" className="hidden dark:block" />
      <span className="max-md:sr-only dark:hidden">پوستهٔ تیره</span>
      <span className="hidden max-md:sr-only dark:inline">پوستهٔ روشن</span>
    </button>
  );
}
