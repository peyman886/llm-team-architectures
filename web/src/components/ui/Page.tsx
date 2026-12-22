import type { ReactNode } from "react";
import { ARCHITECTURE_NAME, hue } from "@/lib/theme";

export function PageTitle({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="mb-6">
      <h1 className="text-[25px] leading-normal font-bold">{title}</h1>
      {children && <p className="mt-1 max-w-[72ch] text-muted">{children}</p>}
    </header>
  );
}

/** A white sheet with a heading, one optional sentence that says what to see, and its content. */
export function Section({ title, note, children, className = "" }: { title: string; note?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`sheet p-5 md:p-6 ${className}`}>
      <h2 className="text-[17px] font-bold">{title}</h2>
      {note && <p className="mt-0.5 max-w-[78ch] text-[14.5px] text-muted">{note}</p>}
      <div className="mt-4">{children}</div>
    </section>
  );
}

/** Architecture letter on its own hue, always with the letter so that colour is never the only cue. */
export function ArchitectureTag({ id, color }: { id: string; color: string }) {
  return (
    <span className="inline-flex items-center gap-2 font-medium">
      <span className="size-2.5 shrink-0 rounded-[3px]" style={{ background: color }} aria-hidden="true" />
      <bdi>{id}</bdi>
    </span>
  );
}

/** "C  خط تولید SOP": the letter and the name are isolated, or right-to-left text would reorder them. */
export function ArchitectureName({ id, dot = false }: { id: string; dot?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap">
      {dot && <span className="size-2.5 shrink-0 rounded-[3px]" style={{ background: hue(id) }} aria-hidden="true" />}
      <bdi className="font-bold">{id}</bdi>
      <span dir="auto" className="text-muted">
        {ARCHITECTURE_NAME[id]}
      </span>
    </span>
  );
}
