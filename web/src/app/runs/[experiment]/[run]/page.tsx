import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Highlighted, languageOf } from "@/components/docs/Code";
import { AgentLegend, RunStrip } from "@/components/trace/RunStrip";
import { TraceViewer } from "@/components/trace/TraceViewer";
import { Workspace } from "@/components/trace/Workspace";
import { PageTitle, Section } from "@/components/ui/Page";
import { experiments, loadRuns, loadTrace, loadWorkspace } from "@/lib/data";
import { ARCHITECTURE_NAME, integer, percent } from "@/lib/theme";

type Props = { params: Promise<{ experiment: string; run: string }> };

export function generateStaticParams() {
  return experiments().flatMap((e) => loadRuns(e.id).map((r) => ({ experiment: e.id, run: r.run_id })));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: (await params).run };
}

export default async function RunPage({ params }: Props) {
  const { experiment, run: runId } = await params;
  const run = loadRuns(experiment).find((r) => r.run_id === runId);
  if (!run) notFound();
  const source = experiments().find((e) => e.id === experiment);
  const tokens = run.steps.reduce((sum, s) => sum + (s.kind === "call" ? s.tokens : 0), 0);
  const files = loadWorkspace(experiment, runId).map((f) => ({ path: f.path, code: <Highlighted code={f.content.trimEnd()} lang={languageOf(f.path)} start={1} /> }));
  const facts: [string, string][] = [
    ["تست عمومی", percent(run.tpr_combined_official ?? run.tpr_official)],
    ["تست پنهان ما", run.tpr_hidden === null ? "–" : percent(run.tpr_hidden)],
    ...(run.cpr !== undefined ? ([["CPR", percent(run.cpr)], ["RegressionRate", String(run.regression_rate)]] as [string, string][]) : []),
    ["فراخوانی مدل", String(run.llm_calls)],
    ["توکن", integer(run.total_tokens)],
    ["پیام", String(run.messages)],
    ["خطای یکپارچگی", String(run.integration_errors)],
    ["زمان", `${integer(run.duration_seconds)} s`],
  ];
  return (
    <>
      <p className="mb-1 text-[14px] text-muted">
        <Link href="/runs/" className="hover:text-ink">
          اجراها
        </Link>
        {" / "}
        {source?.title}، {source?.note}
      </p>
      <PageTitle title={`${run.run_id.replaceAll("_", " · ")}`}>
        سناریوی {run.scenario === 1 ? "۱ (ساخت از صفر)" : "۲ (تغییر نیازمندی)"}، معماری {ARCHITECTURE_NAME[run.architecture]}، تکرار {run.trial.toLocaleString("fa-IR")}
      </PageTitle>
      <div className="flex flex-col gap-5">
        <section className="sheet p-5 md:p-6">
          <dl className="mb-5 flex flex-wrap gap-x-9 gap-y-3">
            {facts.map(([label, value]) => (
              <div key={label}>
                <dt className="text-[13px] text-muted">{label}</dt>
                <dd className="num text-[19px] leading-7 font-bold">{value}</dd>
              </div>
            ))}
          </dl>
          <RunStrip steps={run.steps} scale={tokens * 1.12} height={30} />
          <div className="mt-4">
            <AgentLegend agents={run.steps.map((s) => s.agent)} />
          </div>
        </section>
        <Section title="بازپخش اجرا" note="با کلیدهای بالا و پایین در فهرست جلو بروید. متن کامل پاسخ هر عامل در کنار آن دیده می‌شود.">
          <TraceViewer events={loadTrace(experiment, runId)} />
        </Section>
        <Section title="فایل‌های نهایی" note="خروجی عامل‌ها، بدون هیچ ویرایش دستی.">
          <Workspace files={files} />
        </Section>
      </div>
    </>
  );
}
