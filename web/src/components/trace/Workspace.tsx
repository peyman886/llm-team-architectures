"use client";

import { useState, type ReactNode } from "react";

/** Final files of a run. The highlighted code is rendered on the server and passed in. */
export function Workspace({ files }: { files: { path: string; code: ReactNode }[] }) {
  const [open, setOpen] = useState(files.find((f) => f.path.endsWith("exchange.py"))?.path ?? files[0]?.path);
  if (!files.length) return <p className="text-muted">این اجرا فایلی به جا نگذاشته است.</p>;
  return (
    <>
      <div dir="ltr" className="mb-3 flex flex-wrap gap-2">
        {files.map((f) => (
          <button key={f.path} type="button" className="chip font-mono !text-[12.5px]" aria-pressed={f.path === open} onClick={() => setOpen(f.path)}>
            {f.path}
          </button>
        ))}
      </div>
      <div className="max-h-[560px] overflow-auto rounded-[8px] border border-border">{files.find((f) => f.path === open)?.code}</div>
    </>
  );
}
