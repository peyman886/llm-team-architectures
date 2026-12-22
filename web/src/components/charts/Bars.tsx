import type { ReactNode } from "react";

export type Bar = { id: string; label: ReactNode; value: number; color: string; text: string; parts?: number[] };

/**
 * Horizontal bars from one baseline, with the value at the tip. Small ticks inside a bar mark the single
 * trials, because a mean of two runs should never hide how far apart they are.
 */
export function Bars({ bars, max }: { bars: Bar[]; max?: number }) {
  const top = max ?? Math.max(...bars.flatMap((b) => [b.value, ...(b.parts ?? [])]), 1e-9);
  return (
    <div className="grid grid-cols-[auto_1fr] items-center gap-x-4 gap-y-3">
      {bars.map((bar) => (
        <div key={bar.id} className="contents">
          <span className="text-[14px]">{bar.label}</span>
          <div className="flex items-center gap-2.5" title={bar.parts ? `trials: ${bar.parts.join(" , ")}` : undefined}>
            <div className="relative h-[20px] min-w-[2px] rounded-e-[4px]" style={{ width: `${(bar.value / top) * 82}%`, background: bar.value ? bar.color : "var(--control)" }}>
              {bar.parts && bar.parts.length > 1 && bar.value > 0 && bar.parts.map((part, i) => (
                <span
                  key={i}
                  className="absolute top-[-3px] h-[26px] w-[2px] bg-ink/70"
                  style={{ insetInlineStart: `calc(${(part / bar.value) * 100}% - 1px)` }}
                />
              ))}
            </div>
            <span className="num text-[14px] font-medium">{bar.text}</span>
          </div>
        </div>
      ))}
    </div>
  );
}
