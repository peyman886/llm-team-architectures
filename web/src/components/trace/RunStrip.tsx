import type { Step } from "@/lib/types";
import { agentHues, integer } from "@/lib/theme";

/**
 * One run in one line. A block is an LLM call: its hue is the agent, its width the tokens it cost.
 * A square on the line is a test run: red while something fails, green when everything passes.
 */
export function RunStrip({ steps, scale, height = 22 }: { steps: Step[]; scale: number; height?: number }) {
  const hues = agentHues(steps.map((s) => s.agent));
  return (
    <div dir="ltr" className="flex w-full items-center gap-[2px]" role="img" aria-label={describe(steps)}>
      {steps.map((step) =>
        step.kind === "call" ? (
          <span
            key={step.event}
            title={`${step.agent}: ${integer(step.tokens)} tokens`}
            className="rounded-[3px]"
            style={{ height, minWidth: 3, width: `${(step.tokens / scale) * 100}%`, background: hues[step.agent] }}
          />
        ) : (
          <span
            key={step.event}
            title={`tests ${step.label} (${step.agent})`}
            className="shrink-0 rounded-[2px]"
            style={{ width: 6, height: height + 8, background: step.green ? "var(--good)" : "var(--bad)" }}
          />
        ),
      )}
    </div>
  );
}

function describe(steps: Step[]): string {
  const calls = steps.filter((s) => s.kind === "call").length;
  const tests = steps.filter((s) => s.kind === "test");
  const red = tests.filter((s) => s.kind === "test" && !s.green).length;
  return `${calls} فراخوانی مدل، ${tests.length} اجرای تست که ${red} مورد آن ناموفق بود`;
}

export function AgentLegend({ agents }: { agents: string[] }) {
  const hues = agentHues(agents);
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1 text-[13.5px]">
      {[...new Set(agents)].map((agent) => (
        <li key={agent} className="flex items-center gap-2">
          <span className="size-2.5 rounded-[3px]" style={{ background: hues[agent] }} aria-hidden="true" />
          <bdi>{agent}</bdi>
        </li>
      ))}
    </ul>
  );
}
