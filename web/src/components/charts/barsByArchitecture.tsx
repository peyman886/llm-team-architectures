import { ArchitectureName } from "@/components/ui/Page";
import { hue, integer, mean } from "@/lib/theme";
import type { Run } from "@/lib/types";
import type { Bar } from "./Bars";

/** One bar per architecture: the mean over its trials, with the single trials kept as ticks. */
export function barsByArchitecture(runs: Run[], value: (run: Run) => number, format: (n: number) => string = integer): Bar[] {
  return [...new Set(runs.map((r) => r.architecture))].sort().map((id) => {
    const parts = runs.filter((r) => r.architecture === id).map(value);
    return { id, label: <ArchitectureName id={id} />, color: hue(id), value: mean(parts), parts, text: format(mean(parts)) };
  });
}
