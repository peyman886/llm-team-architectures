"use client";

import Link from "next/link";
import { useState } from "react";
import { LAYERS, MODULES, shortName, toneOf, type Module } from "@/lib/modules";

type Relation = "selected" | "used" | "user" | "other";

/** The floors of the code. Choosing a module shows its job, what it uses and who uses it. */
export function ModuleMap() {
  const [name, setName] = useState("core.agent");
  const selected = MODULES.find((m) => m.name === name)!;
  const users = MODULES.filter((m) => m.uses.includes(name));

  const relationOf = (m: Module): Relation => {
    if (m.name === name) return "selected";
    if (selected.uses.includes(m.name)) return "used";
    return m.uses.includes(name) ? "user" : "other";
  };

  return (
    <div className="my-6 grid items-start gap-3 text-[14px] leading-6 md:grid-cols-[minmax(0,1fr)_290px]">
      <div className="flex flex-col gap-2">
        {LAYERS.map((layer) => (
          <section key={layer.id} className="rounded-[12px] px-3 pt-2 pb-3" style={{ background: toneOf(layer.id)[0] }}>
            <p className="!mt-0 !mb-1.5">
              <b>{layer.title}</b> <span className="text-[13px] text-muted">{layer.question}</span>
            </p>
            <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
              {MODULES.filter((m) => m.layer === layer.id).map((m) => (
                <Card key={m.name} module={m} relation={relationOf(m)} onSelect={() => setName(m.name)} />
              ))}
            </div>
          </section>
        ))}
      </div>
      <Details module={selected} users={users} onSelect={setName} />
    </div>
  );
}

const STYLES: Record<Relation, string> = {
  selected: "bg-ink text-surface",
  used: "bg-surface border-2",
  user: "bg-surface border-2 border-dashed",
  other: "bg-surface opacity-70 hover:opacity-100",
};

function Card({ module, relation, onSelect }: { module: Module; relation: Relation; onSelect: () => void }) {
  const linked = relation === "used" || relation === "user";
  return (
    <button
      type="button"
      aria-pressed={relation === "selected"}
      onClick={onSelect}
      className={`min-h-[58px] rounded-[8px] border border-transparent px-2 py-1 text-center transition-opacity ${STYLES[relation]}`}
      style={linked ? { borderColor: toneOf(module.layer)[1] } : undefined}
    >
      <span dir="ltr" className="block truncate text-[13.5px] font-bold">
        {shortName(module)}
      </span>
      <span className={`block text-[12.5px] leading-5 ${relation === "selected" ? "" : "text-muted"}`}>{module.role}</span>
    </button>
  );
}

function Details({ module, users, onSelect }: { module: Module; users: Module[]; onSelect: (name: string) => void }) {
  const used = MODULES.filter((m) => module.uses.includes(m.name));
  return (
    <aside aria-live="polite" className="sheet sticky bottom-2 max-h-[46vh] overflow-auto px-4 py-3 md:top-4 md:bottom-auto md:max-h-none">
      <p dir="ltr" className="!my-0 text-right font-mono text-[12.5px] break-all text-muted">
        {module.file}
      </p>
      <p className="!mt-1.5 !mb-2">{module.does}</p>
      <div className="hidden md:block">
        <p className="!my-0 text-[13px] text-muted">اسم‌های مهم</p>
        <p dir="ltr" className="!mt-0 !mb-2 text-right font-mono text-[12.5px]">
          {module.symbols}
        </p>
        <Names title="از این‌ها استفاده می‌کند (خط پر)" modules={used} none="از هیچ ماژول ما" onSelect={onSelect} />
        <Names title="این‌ها از آن استفاده می‌کنند (خط‌چین)" modules={users} none="هیچ‌کس؛ خودش نقطهٔ شروع است" onSelect={onSelect} />
      </div>
      <Link href={`/docs/${module.page}/`}>توضیح کامل کد</Link>
    </aside>
  );
}

function Names({ title, modules, none, onSelect }: { title: string; modules: Module[]; none: string; onSelect: (name: string) => void }) {
  return (
    <>
      <p className="!my-0 text-[13px] text-muted">{title}</p>
      <div className="mb-2 flex flex-wrap gap-1 pt-1">
        {modules.length === 0 && <span>{none}</span>}
        {modules.map((m) => (
          <button
            key={m.name}
            type="button"
            dir="ltr"
            onClick={() => onSelect(m.name)}
            className="rounded-[6px] px-1.5 text-[12.5px] leading-6 hover:underline"
            style={{ background: toneOf(m.layer)[0] }}
          >
            {shortName(m)}
          </button>
        ))}
      </div>
    </>
  );
}
