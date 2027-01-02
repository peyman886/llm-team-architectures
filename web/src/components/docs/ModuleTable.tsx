import Link from "next/link";
import { LAYERS, MODULES, toneOf } from "@/lib/modules";

/** Every file of `src/teamlab` with its job, from the entry point down to the foundation. */
export function ModuleTable() {
  return (
    <div className="sheet my-6 overflow-x-auto">
      <table className="table">
        <thead>
          <tr>
            <th>فایل</th>
            <th>کارش چیست</th>
            <th>اسم‌های مهم</th>
          </tr>
        </thead>
        {LAYERS.map((layer) => (
          <tbody key={layer.id}>
            <tr style={{ background: toneOf(layer.id)[0] }}>
              <th colSpan={3} scope="rowgroup">
                {layer.title}: {layer.question}
              </th>
            </tr>
            {MODULES.filter((m) => m.layer === layer.id).map((m) => (
              <tr key={m.name}>
                <td className="align-top">
                  <Link href={`/docs/${m.page}/`} dir="ltr" className="whitespace-nowrap">
                    {m.file.replace("src/teamlab/", "")}
                  </Link>
                  <span className="block text-[13px] text-muted">{m.lines} خط</span>
                </td>
                <td className="min-w-[280px] align-top !whitespace-normal">{m.does}</td>
                <td dir="ltr" className="min-w-[180px] text-right align-top font-mono text-[12.5px] !whitespace-normal">
                  {m.symbols}
                </td>
              </tr>
            ))}
          </tbody>
        ))}
      </table>
    </div>
  );
}
