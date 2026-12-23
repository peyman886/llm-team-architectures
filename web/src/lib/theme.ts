/** Colour follows the entity: an architecture keeps its hue on every page. */
const ARCHITECTURE_HUE: Record<string, string> = {
  A: "var(--arch-a)",
  B: "var(--arch-b)",
  C: "var(--arch-c)",
  D: "var(--arch-d)",
  "C-GUARD": "var(--arch-c)",
  "C-TRUST": "var(--arch-neutral)",
};

export const ARCHITECTURE_NAME: Record<string, string> = {
  A: "تک‌عامل",
  B: "تیم با گفت‌وگوی آزاد",
  C: "خط تولید SOP",
  D: "Contract Net",
  "C-TRUST": "C با اعتماد به گزارش",
  "C-GUARD": "C با راستی‌آزمایی",
};

export function hue(architecture: string): string {
  return ARCHITECTURE_HUE[architecture] ?? "var(--arch-neutral)";
}

/** Hue of an agent inside one run, by order of appearance. The orchestrator stays grey. */
export function agentHues(agents: string[]): Record<string, string> {
  const slots = ["var(--slot-1)", "var(--slot-2)", "var(--slot-3)", "var(--slot-4)", "var(--slot-5)"];
  const hues: Record<string, string> = { orchestrator: "var(--arch-neutral)" };
  let next = 0;
  for (const agent of agents) if (!(agent in hues)) hues[agent] = slots[next++ % slots.length];
  return hues;
}

export function mean(values: number[]): number {
  return values.length ? values.reduce((a, b) => a + b, 0) / values.length : 0;
}

export const integer = (n: number) => Math.round(n).toLocaleString("en-US");
/** A mean of small counts keeps one decimal: 3 and 4 calls are 3.5 on average, not 4. */
export const count = (n: number) => (n < 100 && !Number.isInteger(n) ? n.toFixed(1) : integer(n));
export const percent = (n: number) => `${(n * 100).toFixed(n === 1 || n === 0 ? 0 : 1)}%`;
