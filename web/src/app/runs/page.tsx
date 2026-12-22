import type { Metadata } from "next";
import { PageTitle, Section } from "@/components/ui/Page";
import { RunTable } from "@/components/ui/RunTable";
import { experiments, loadRuns } from "@/lib/data";

export const metadata: Metadata = { title: "اجراها" };

export default function RunsPage() {
  return (
    <>
      <PageTitle title="همهٔ اجراها">
        هر سطر یک اجراست. هر بلوک رنگی یک فراخوانی مدل است و پهنای آن توکن مصرفی را نشان می‌دهد؛ رنگ، عامل را مشخص می‌کند. خط
        قرمز یعنی اجرای تست ناموفق بوده و خط سبز یعنی همهٔ تست‌ها قبول شده‌اند.
      </PageTitle>
      <div className="flex flex-col gap-5">
        {experiments().map((e) => (
          <Section key={e.id} title={e.title} note={e.note}>
            <RunTable runs={loadRuns(e.id)} />
          </Section>
        ))}
      </div>
    </>
  );
}
