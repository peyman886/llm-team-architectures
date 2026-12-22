import { BookOpenText, GitCompareArrows, LayoutDashboard, ListTree } from "lucide-react";

export const NAV = [
  { href: "/", label: "نمای کلی", icon: LayoutDashboard },
  { href: "/runs/", label: "اجراها", icon: ListTree },
  { href: "/compare/", label: "مقایسه‌ها", icon: GitCompareArrows },
  { href: "/docs/", label: "مستندات", icon: BookOpenText },
];

export function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname.startsWith(href.replace(/\/$/, ""));
}
