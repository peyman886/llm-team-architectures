import type { Metadata } from "next";
import type { ReactNode } from "react";
import { MetricTable, type Column } from "@/components/ui/MetricTable";
import { PageTitle, Section } from "@/components/ui/Page";
import { FINDINGS } from "@/content/findings";
import { loadRuns } from "@/lib/data";
import type { Run } from "@/lib/types";

export const metadata: Metadata = { title: "مقایسه‌ها" };

type Comparison = { id: string; title: string; finding: string; columns: Column[]; change?: boolean };

export default function ComparePage() {
  const main = loadRuns("main");
  const second = loadRuns("gemini-flash-lite");
  const auction = loadRuns("contract-net");
  const comparisons: Comparison[] = [
    { id: "build", title: "سناریوی ۱: ساخت از صفر", finding: FINDINGS.build, columns: columns(main, 1) },
    { id: "change", title: "سناریوی ۲: تغییر نیازمندی", finding: FINDINGS.change, columns: columns(main, 2), change: true },
    { id: "models", title: "مدل دوم، سناریوی ۱", finding: FINDINGS.models, columns: columns(second, 1) },
    { id: "models-change", title: "مدل دوم، سناریوی ۲", finding: "", columns: columns(second, 2), change: true },
    {
      id: "contract-net",
      title: "امتیازی ۱: تقسیم کار با مناقصه در برابر خط تولید",
      finding: FINDINGS.contractNet,
      columns: [...columns(main, 2).filter((c) => c.id === "C"), ...columns(auction, 2)],
      change: true,
    },
    { id: "faulty-peer", title: "امتیازی ۲: وقتی یک همکار دروغ می‌گوید", finding: FINDINGS.faultyPeer, columns: columns(loadRuns("faulty-peer"), 1) },
    { id: "trading-fee", title: "امتیازی ۳: کارمزد و پایستگی پول", finding: FINDINGS.tradingFee, columns: columns(loadRuns("trading-fee"), 2), change: true },
  ];
  const shown = comparisons.filter((c) => c.columns.some((column) => column.runs.length));
  return (
    <>
      <PageTitle title="مقایسه‌ها">
        عدد پررنگ میانگین دو تکرار است و عددهای کنارش تک‌تک تکرارها. دو تکرار برای ادعای آماری کافی نیست؛ این جدول‌ها فقط آنچه را که دیده شد
        نشان می‌دهند.
      </PageTitle>
      <nav aria-label="مقایسه‌ها" className="mb-5 flex flex-wrap gap-2">
        {shown.map((c) => (
          <a key={c.id} href={`#${c.id}`} className="chip inline-flex items-center">
            {c.title}
          </a>
        ))}
      </nav>
      <div className="flex flex-col gap-5">
        {shown.map((c) => (
          <Anchor key={c.id} id={c.id}>
            <Section title={c.title} note={c.finding}>
              <MetricTable columns={c.columns} change={c.change} />
            </Section>
          </Anchor>
        ))}
      </div>
    </>
  );
}

function Anchor({ id, children }: { id: string; children: ReactNode }) {
  return (
    <div id={id} className="scroll-mt-4">
      {children}
    </div>
  );
}

function columns(runs: Run[], scenario: 1 | 2): Column[] {
  const chosen = runs.filter((r) => r.scenario === scenario);
  return [...new Set(chosen.map((r) => r.architecture))].sort().map((id) => ({ id, runs: chosen.filter((r) => r.architecture === id) }));
}
