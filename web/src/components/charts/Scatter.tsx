"use client";

import { useState } from "react";
import { ArchitectureName } from "@/components/ui/Page";
import { hue, integer, percent } from "@/lib/theme";

export type Dot = { id: string; architecture: string; x: number; y: number };

const W = 720;
const H = 400;
const PAD = { left: 56, right: 26, top: 18, bottom: 44 };

/** Test pass rate (y) against tokens (x). One dot per run. */
export function Scatter({ dots, yMin }: { dots: Dot[]; yMin: number }) {
  const [active, setActive] = useState<Dot | null>(null);
  const step = niceStep(Math.max(...dots.map((d) => d.x)));
  const xMax = Math.ceil((Math.max(...dots.map((d) => d.x)) * 1.06) / step) * step;
  const x = (v: number) => PAD.left + (v / xMax) * (W - PAD.left - PAD.right);
  const y = (v: number) => H - PAD.bottom - ((v - yMin) / (1 - yMin)) * (H - PAD.top - PAD.bottom - 8);
  const xTicks = Array.from({ length: Math.round(xMax / step) + 1 }, (_, i) => i * step);
  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => yMin + t * (1 - yMin));
  const architectures = [...new Set(dots.map((d) => d.architecture))].sort();
  return (
    <figure>
      <div dir="ltr" className="relative">
        <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label="نرخ قبولی تست در برابر توکن مصرفی">
          {yTicks.map((t) => (
            <g key={t}>
              <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} stroke="var(--rule)" />
              <text x={PAD.left - 10} y={y(t) + 4} textAnchor="end" fontSize="12" fill="var(--muted)">
                {percent(t).replace(".0%", "%")}
              </text>
            </g>
          ))}
          {xTicks.map((t) => (
            <text key={t} x={x(t)} y={H - PAD.bottom + 20} textAnchor="middle" fontSize="12" fill="var(--muted)">
              {t === 0 ? "0" : `${t / 1000}K`}
            </text>
          ))}
          <text x={(PAD.left + W - PAD.right) / 2} y={H - 4} textAnchor="middle" fontSize="12.5" fill="var(--muted)" direction="rtl">
            کل توکن مصرفی هر اجرا
          </text>
          {dots.map((d) => (
            <g key={d.id} onMouseEnter={() => setActive(d)} onMouseLeave={() => setActive(null)} onFocus={() => setActive(d)} onBlur={() => setActive(null)} tabIndex={0}>
              <circle cx={x(d.x)} cy={y(d.y)} r="16" fill="transparent" />
              <circle cx={x(d.x)} cy={y(d.y)} r={active?.id === d.id ? 9 : 7} fill={hue(d.architecture)} stroke="var(--surface)" strokeWidth="2" />
            </g>
          ))}
        </svg>
        {active && (
          <div
            className="pointer-events-none absolute rounded-[8px] border border-border bg-surface px-3 py-1.5 text-[13px] whitespace-nowrap shadow-md"
            style={{ left: `${(x(active.x) / W) * 100}%`, top: `${(y(active.y) / H) * 100}%`, transform: `translate(${active.x > xMax / 2 ? "calc(-100% - 14px)" : "14px"}, -20%)` }}
          >
            <b>{active.id}</b>
            <br />
            {percent(active.y)} · {integer(active.x)} tokens
          </div>
        )}
      </div>
      <figcaption className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-[14px]">
        {architectures.map((id) => (
          <ArchitectureName key={id} id={id} dot />
        ))}
      </figcaption>
    </figure>
  );
}

function niceStep(max: number): number {
  const raw = max / 5;
  const power = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 5, 10].map((m) => m * power).find((s) => s >= raw)!;
}
