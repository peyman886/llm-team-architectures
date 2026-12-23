import Link from "next/link";
import { Bars } from "@/components/charts/Bars";
import { barsByArchitecture } from "@/components/charts/barsByArchitecture";
import { Scatter } from "@/components/charts/Scatter";
import { PageTitle, Section } from "@/components/ui/Page";
import { RunTable } from "@/components/ui/RunTable";
import { loadRuns } from "@/lib/data";
import type { Run } from "@/lib/types";

export default function OverviewPage() {
  const runs = loadRuns("main");
  const build = runs.filter((r) => r.scenario === 1);
  const quality = (r: Run) => r.tpr_hidden ?? r.tpr;
  return (
    <>
      <PageTitle title="یک عامل بهتر کد می‌زند یا یک تیم؟">
        سه معماری با یک مدل، یک مشخصات و یک بودجه، یک صرافی کوچک را از صفر ساختند و بعد با تغییر نیازمندی روبه‌رو شدند. همهٔ
        عددهای این صفحه از فایل‌های اجرا خوانده می‌شوند.
      </PageTitle>
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[3fr_2fr] *:min-w-0">
        <Section title="کیفیت در برابر هزینه" note="هر نقطه یک اجرای سناریوی ۱ یا ۲ است. محور عمودی، نرخ قبولی در تست‌های عمومی و پنهان با هم است.">
          <Scatter
            yMin={Math.min(0.8, ...runs.map((r) => Math.floor(quality(r) * 10) / 10))}
            dots={runs.map((r) => ({ id: r.run_id, architecture: r.architecture, x: r.total_tokens, y: quality(r) }))}
          />
        </Section>
        <div className="flex flex-col gap-5">
          <Section title="توکن برای ساخت از صفر" note="میانگین دو تکرار؛ خط‌های باریک هر تکرار را جدا نشان می‌دهند.">
            <Bars bars={barsByArchitecture(build, (r) => r.total_tokens)} />
          </Section>
          <Section title="خطای یکپارچگی در ساخت" note="تداخل فایل، نوشتن غیرمجاز و خطاهایی مثل ImportError.">
            <Bars bars={barsByArchitecture(build, (r) => r.integration_errors)} />
          </Section>
        </div>
        <Section title="ده اجرای رسمی" className="lg:col-span-2" note="روی نام هر اجرا بزنید تا گفت‌وگوی عامل‌ها را گام به گام ببینید. 0% در تست پنهان یعنی کد در یکی از تست‌ها وارد حلقهٔ بی‌نهایت شد و ارزیاب کل فایل را صفر حساب کرد.">
          <RunTable runs={runs} />
          <p className="mt-4 text-[14px]">
            <Link href="/compare/" className="text-link underline underline-offset-4">
              مقایسهٔ کامل، سری دوم مدل و بخش‌های امتیازی
            </Link>
          </p>
        </Section>
      </div>
    </>
  );
}
