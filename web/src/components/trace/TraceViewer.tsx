"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import type { TraceEvent } from "@/lib/types";
import { agentHues, integer } from "@/lib/theme";

const FILTERS = [
  { id: "key", label: "رویدادهای مهم" },
  { id: "problem", label: "فقط خطاها" },
  { id: "talk", label: "پیام و تحویل" },
  { id: "all", label: "همه" },
] as const;

type FilterId = (typeof FILTERS)[number]["id"];

const TALK = ["message", "handoff", "handoff_ack", "claim_mismatch"];
const MINOR = ["handoff_ack", "run_settings", "llm_call"];

function matches(event: TraceEvent, filter: FilterId): boolean {
  if (filter === "all") return true;
  if (filter === "problem") return event.status !== "ok";
  if (filter === "talk") return TALK.includes(event.type);
  return !MINOR.includes(event.type);
}

/** Replays a run event by event: the list on one side, the full text of the chosen event on the other. */
export function TraceViewer({ events }: { events: TraceEvent[] }) {
  const [filter, setFilter] = useState<FilterId>("key");
  const [selected, setSelected] = useState(0);
  const hues = useMemo(() => agentHues(events.map((e) => e.agent)), [events]);
  const visible = useMemo(() => events.filter((e) => matches(e, filter)), [events, filter]);
  const position = Math.max(0, visible.findIndex((e) => e.index >= selected));
  const current = visible[position];
  const list = useRef<HTMLOListElement>(null);

  useEffect(() => {
    const row = list.current?.children[position] as HTMLElement | undefined;
    if (row && list.current) list.current.scrollTop = row.offsetTop - list.current.clientHeight / 2;
  }, [position]);

  const move = (delta: number) => {
    const next = visible[position + delta];
    if (next) setSelected(next.index);
  };

  return (
    <div
      onKeyDown={(e) => {
        if (e.key === "ArrowDown") move(1);
        else if (e.key === "ArrowUp") move(-1);
        else return;
        e.preventDefault();
      }}
    >
      <div className="mb-3 flex flex-wrap items-center gap-2">
        {FILTERS.map((f) => (
          <button key={f.id} type="button" className="chip" aria-pressed={filter === f.id} onClick={() => setFilter(f.id)}>
            {f.label} <span className="num opacity-70">{events.filter((e) => matches(e, f.id)).length}</span>
          </button>
        ))}
        <span className="ms-auto flex items-center gap-1.5">
          <button type="button" className="chip" onClick={() => move(-1)} disabled={position === 0} aria-label="رویداد قبلی">
            <ChevronRight size={16} aria-hidden="true" />
          </button>
          <span className="num min-w-[64px] text-center text-[14px] text-muted">
            {visible.length ? position + 1 : 0} / {visible.length}
          </span>
          <button type="button" className="chip" onClick={() => move(1)} disabled={position >= visible.length - 1} aria-label="رویداد بعدی">
            <ChevronLeft size={16} aria-hidden="true" />
          </button>
        </span>
      </div>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <ol ref={list} className="relative h-[560px] overflow-y-auto rounded-[8px] border border-border">
          {visible.map((e) => (
            <li key={e.index}>
              <button
                type="button"
                onClick={() => setSelected(e.index)}
                aria-current={e === current ? "true" : undefined}
                className="flex w-full items-start gap-3 border-b border-rule px-3 py-2 text-start transition-colors hover:bg-raised aria-[current=true]:bg-active"
              >
                <span className="num w-[44px] shrink-0 pt-0.5 text-[12.5px] text-muted">{e.seconds.toFixed(0)}s</span>
                <span className="mt-2 size-2.5 shrink-0 rounded-[3px]" style={{ background: hues[e.agent] }} aria-hidden="true" />
                <span className="min-w-0 flex-1">
                  <span className="block text-[14px] leading-6 [overflow-wrap:anywhere]">{e.title}</span>
                  <span className="text-[12.5px] text-muted">
                    <bdi>{e.agent}</bdi>
                    {e.tokens > 0 && <span> · {integer(e.tokens)} توکن</span>}
                  </span>
                </span>
                {e.status !== "ok" && <span className="pill pill-bad">{STATUS[e.status] ?? e.status}</span>}
              </button>
            </li>
          ))}
        </ol>
        <div className="flex h-[560px] flex-col overflow-hidden rounded-[8px] border border-border bg-raised">
          {current ? (
            <>
              <div className="border-b border-border bg-surface px-4 py-2.5">
                <p className="font-medium [overflow-wrap:anywhere]">{current.title}</p>
                <p className="text-[13px] text-muted">
                  <bdi>{current.agent}</bdi> · <bdi className="font-mono text-[12px]">{current.type}</bdi> · ثانیهٔ {current.seconds.toFixed(1)}
                </p>
              </div>
              <pre dir="ltr" className="flex-1 overflow-auto p-4 font-mono text-[12.5px] leading-[1.65] whitespace-pre-wrap [overflow-wrap:anywhere]">
                {current.detail ?? "(no further text in the trace)"}
              </pre>
            </>
          ) : (
            <p className="p-4 text-muted">در این اجرا رویدادی از این نوع نیست.</p>
          )}
        </div>
      </div>
    </div>
  );
}

const STATUS: Record<string, string> = { failed: "ناموفق", rejected: "رد شد", error: "خطا", stopped: "متوقف" };
