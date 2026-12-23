/** One row of `per_run` in metrics_summary.json (only the fields the site shows). */
export type RunMetrics = {
  run_id: string;
  scenario: 1 | 2;
  architecture: string;
  trial: number;
  build_valid: number;
  api_compliance: number;
  tpr_public: number;
  tpr_official: number;
  tpr_change_official?: number;
  tpr_combined_official?: number;
  cpr?: number;
  regression_rate?: number | "N/A";
  trace_valid: boolean;
  llm_calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  messages: number;
  file_overwrites: number;
  ownership_rejected: number;
  test_integration_errors: number;
  integration_errors: number;
  public_test_invocations: number;
  handoff_validity: number | "N/A";
  duration_seconds: number;
  run_success: number;
};

export type Run = RunMetrics & {
  experiment: string;
  /** Public test pass rate; in scenario 2 over the old and the new tests together. */
  tpr: number;
  /** Test pass rate including our own extra tests, which the agents never saw. */
  tpr_hidden: number | null;
  steps: Step[];
};

/** One LLM call or test run, the two things the run strip draws. */
export type Step =
  | { kind: "call"; agent: string; tokens: number; event: number }
  | { kind: "test"; agent: string; green: boolean; label: string; event: number };

export type TraceEvent = {
  index: number;
  seconds: number;
  agent: string;
  type: string;
  status: string;
  title: string;
  detail: string | null;
  tokens: number;
};

export type WorkspaceFile = { path: string; content: string };

export type Experiment = { id: string; title: string; note: string; dir: string };
