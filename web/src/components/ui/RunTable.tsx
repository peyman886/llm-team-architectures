import Link from "next/link";
import { RunStrip } from "@/components/trace/RunStrip";
import { hue, integer, percent } from "@/lib/theme";
import type { Run } from "@/lib/types";
import { ArchitectureTag } from "./Page";

/** Every run of an experiment as one line: what it was, how it went, what it cost. */
export function RunTable({ runs }: { runs: Run[] }) {
  const scale = Math.max(...runs.map((r) => r.steps.reduce((sum, s) => sum + (s.kind === "call" ? s.tokens : 0), 0))) * 1.25;
  return (
    <div className="overflow-x-auto">
      <table className="table min-w-[860px]">
        <thead>
          <tr>
            <th>اجرا</th>
            <th className="w-[44%]">مسیر اجرا</th>
            <th className="n">فراخوانی</th>
            <th className="n">توکن</th>
            <th className="n">تست عمومی</th>
            <th className="n">تست پنهان ما</th>
          </tr>
        </thead>
        <tbody>
          {runs.map((run) => (
            <tr key={run.run_id} className="transition-colors hover:bg-raised">
              <td className="whitespace-nowrap">
                <Link href={`/runs/${run.experiment}/${run.run_id}/`} className="font-medium hover:underline">
                  <ArchitectureTag id={run.run_id} color={hue(run.architecture)} />
                </Link>
              </td>
              <td>
                <RunStrip steps={run.steps} scale={scale} height={16} />
              </td>
              <td className="n">{run.llm_calls}</td>
              <td className="n">{integer(run.total_tokens)}</td>
              <td className="n">{percent(run.tpr_combined_official ?? run.tpr_official)}</td>
              <td className="n">{run.tpr_hidden === null ? "–" : percent(run.tpr_hidden)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
