import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { describeEvent } from "./events";
import type { Experiment, Run, RunMetrics, Step, TraceEvent, WorkspaceFile } from "./types";

/** Repository root. TEAMLAB_DATA points somewhere else while no official results exist yet. */
export const ROOT = path.resolve(process.cwd(), "..");
const DATA = path.resolve(process.cwd(), process.env.TEAMLAB_DATA ?? "..");

const ALL_EXPERIMENTS: Experiment[] = [
  { id: "main", title: "اجراهای رسمی", note: "مدل لوکال Qwen4-35B-A3B", dir: "." },
  { id: "gemini-flash-lite", title: "سری دوم مدل", note: "Gemini 3.5 Flash-Lite", dir: "experiments/gemini-flash-lite" },
  { id: "contract-net", title: "امتیازی ۱: Contract Net", note: "معماری D", dir: "experiments/contract-net" },
  { id: "contract-net-from-c", title: "امتیازی ۱: Contract Net از کد C", note: "معماری D، شروع برابر", dir: "experiments/contract-net-from-c" },
  { id: "faulty-peer", title: "امتیازی ۲: همکار معیوب", note: "C-TRUST و C-GUARD", dir: "experiments/faulty-peer" },
  { id: "trading-fee", title: "امتیازی ۳: کارمزد", note: "تغییر نیازمندی دوم", dir: "experiments/trading-fee" },
];

type RawEvent = {
  timestamp: string;
  agent_id: string;
  event_type: string;
  payload: Record<string, unknown>;
  file_version: number | null;
  status: string;
  token_usage: { total_tokens?: number };
};

function readJson<T>(file: string): T | null {
  return existsSync(file) ? (JSON.parse(readFileSync(file, "utf-8")) as T) : null;
}

/** Experiments that already have results. */
export function experiments(): Experiment[] {
  return ALL_EXPERIMENTS.filter((e) => existsSync(path.join(DATA, e.dir, "metrics_summary.json")));
}

export function loadRuns(experimentId: string): Run[] {
  const experiment = experiments().find((e) => e.id === experimentId);
  if (!experiment) return [];
  const dir = path.join(DATA, experiment.dir);
  const metrics = readJson<{ per_run: Record<string, RunMetrics> }>(path.join(dir, "metrics_summary.json"));
  const hidden = readJson<{ per_run: Record<string, RunMetrics> }>(path.join(dir, "metrics_hidden.json"));
  return Object.values(metrics?.per_run ?? {}).map((run) => {
    const strict = hidden?.per_run[run.run_id];
    return {
      ...run,
      experiment: experimentId,
      tpr: run.tpr_combined_official ?? run.tpr_official,
      tpr_hidden: strict ? (strict.tpr_combined_official ?? strict.tpr_official) : null,
      steps: toSteps(readTrace(experimentId, run.run_id)),
    };
  });
}

function readTrace(experimentId: string, runId: string): RawEvent[] {
  const experiment = ALL_EXPERIMENTS.find((e) => e.id === experimentId)!;
  const file = path.join(DATA, experiment.dir, "logs", `${runId}.jsonl`);
  if (!existsSync(file)) return [];
  return readFileSync(file, "utf-8")
    .split("\n")
    .filter((line) => line.trim())
    .map((line) => JSON.parse(line) as RawEvent)
    .filter((e) => !["files_list", "file_read"].includes(String(e.payload.tool)));
}

function toSteps(events: RawEvent[]): Step[] {
  const steps: Step[] = [];
  events.forEach((e, event) => {
    if (e.event_type === "llm_call") {
      steps.push({ kind: "call", agent: e.agent_id, tokens: e.token_usage.total_tokens ?? 0, event });
    } else if (e.payload.tool === "run_public_tests") {
      const { passed, failed, errors } = e.payload as { passed: number; failed: number; errors: number };
      steps.push({ kind: "test", agent: e.agent_id, green: e.status === "ok", label: `${passed}/${passed + failed + errors}`, event });
    }
  });
  return steps;
}

export function loadTrace(experimentId: string, runId: string): TraceEvent[] {
  const events = readTrace(experimentId, runId);
  const start = events.length ? Date.parse(events[0].timestamp) : 0;
  return events.map((e, index) => ({
    index,
    seconds: (Date.parse(e.timestamp) - start) / 1000,
    agent: e.agent_id,
    type: e.event_type,
    status: e.status,
    tokens: e.token_usage.total_tokens ?? 0,
    ...describeEvent(e.event_type, e.payload, e.file_version),
  }));
}

/** Final state of the workspace, exactly as the agents left it. */
export function loadWorkspace(experimentId: string, runId: string): WorkspaceFile[] {
  const experiment = ALL_EXPERIMENTS.find((e) => e.id === experimentId)!;
  const base = path.join(DATA, experiment.dir, "runs", runId);
  const files: WorkspaceFile[] = [];
  const walk = (dir: string) => {
    for (const name of readdirSync(dir).sort()) {
      const full = path.join(dir, name);
      if (name === "__pycache__") continue;
      if (statSync(full).isDirectory()) walk(full);
      else files.push({ path: path.relative(base, full).replaceAll("\\", "/"), content: readFileSync(full, "utf-8") });
    }
  };
  if (existsSync(base)) walk(base);
  return files;
}
