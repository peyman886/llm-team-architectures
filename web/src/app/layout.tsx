import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Shell } from "@/components/shell/Shell";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "تیم‌های عامل", template: "%s · تیم‌های عامل" },
  description: "مقایسهٔ معماری‌های تیمی عامل‌های LLM در ساخت و تغییر یک نرم‌افزار",
};

const APPLY_SAVED_THEME = `document.documentElement.dataset.theme = localStorage.getItem("theme") ?? "light"`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="fa" dir="rtl" data-theme="light" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: APPLY_SAVED_THEME }} />
      </head>
      <body>
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
