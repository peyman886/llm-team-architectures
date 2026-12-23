import { count, integer, mean, percent } from "@/lib/theme";
import type { Run } from "@/lib/types";
import { ArchitectureName } from "./Page";

type Metric = { key: keyof Run; label: string; format: (n: number) => string };

const seconds = (n: number) => `${Math.round(n)} s`;

const ALWAYS: Metric[] = [
  { key: "tpr_official", label: "قبولی تست عمومی", format: percent },
  { key: "tpr_hidden", label: "قبولی با تست‌های پنهان ما", format: percent },
  { key: "api_compliance", label: "انطباق API", format: percent },
  { key: "run_success", label: "اجرای موفق", format: percent },
  { key: "total_tokens", label: "کل توکن", format: integer },
  { key: "llm_calls", label: "فراخوانی مدل", format: count },
  { key: "messages", label: "پیام بین عامل‌ها", format: count },
  { key: "file_overwrites", label: "بازنویسی فایل دیگران", format: count },
  { key: "integration_errors", label: "خطای یکپارچگی", format: count },
  { key: "handoff_validity", label: "اعتبار تحویل", format: percent },
  { key: "duration_seconds", label: "زمان", format: seconds },
];

const AFTER_CHANGE: Metric[] = [
  { key: "cpr", label: "قبولی تست‌های تغییر (CPR)", format: percent },
  { key: "regression_rate", label: "نرخ پسرفت (RegressionRate)", format: percent },
];

export type Column = { id: string; title?: string; runs: Run[] };

/** One column per architecture for the runs of a scenario. */
export function columns(runs: Run[], scenario: number): Column[] {
  const chosen = runs.filter((r) => r.scenario === scenario);
  return [...new Set(chosen.map((r) => r.architecture))].sort().map((id) => ({ id, runs: chosen.filter((r) => r.architecture === id) }));
}

/** Metrics as rows, teams as columns. The mean is in bold; the single trials stand next to it. */
export function MetricTable({ columns, change = false }: { columns: Column[]; change?: boolean }) {
  const metrics = (change ? [...AFTER_CHANGE, ...ALWAYS] : ALWAYS).filter((m) => columns.some((c) => numbers(c.runs, m.key).length));
  return (
    <div className="overflow-x-auto">
      <table className="table min-w-[640px]">
        <thead>
          <tr>
            <th>سنجه</th>
            {columns.map((c) => (
              <th key={c.id + c.title}>
                <ArchitectureName id={c.id} dot />
                {c.title && <span className="block font-normal">{c.title}</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {metrics.map((m) => (
            <tr key={m.key}>
              <td>{m.label}</td>
              {columns.map((c) => {
                const values = numbers(c.runs, m.key);
                return (
                  <td key={c.id + c.title}>
                    <span className="num">
                      <b className="font-bold">{values.length ? m.format(mean(values)) : "–"}</b>
                      {new Set(values).size > 1 && <span className="ms-2 text-[12.5px] text-muted">{values.map(m.format).join(" / ")}</span>}
                    </span>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function numbers(runs: Run[], key: keyof Run): number[] {
  return runs.map((r) => r[key]).filter((v): v is number => typeof v === "number");
}
