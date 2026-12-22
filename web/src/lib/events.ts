/** Turns one raw trace event into a short Persian title and an optional longer text. */
export function describeEvent(
  type: string,
  payload: Record<string, unknown>,
  version: number | null,
): { title: string; detail: string | null } {
  const p = payload as Record<string, string>;
  const v = version ? ` نسخهٔ ${version}` : "";
  switch (type) {
    case "run_start":
      return { title: "شروع اجرا", detail: json(payload) };
    case "run_settings":
      return { title: "تنظیمات اجرا", detail: json(payload) };
    case "llm_call":
      return { title: `فراخوانی مدل، شمارهٔ ${p.call_index}`, detail: null };
    case "agent_reply":
      return { title: "پاسخ کامل عامل", detail: p.text };
    case "message":
      return { title: `پیام به ${p.receiver}${p.performative ? ` (${p.performative})` : ""}`, detail: p.content };
    case "handoff":
      return { title: `تحویل ${p.artifact_ref}${v} به ${p.receiver}`, detail: p.notes || null };
    case "handoff_ack":
      return { title: `تأیید دریافت ${p.artifact_ref}${v} از ${p.sender}`, detail: null };
    case "file_overwrite":
      return { title: `بازنویسی فایل دیگران: ${p.path}${v}`, detail: json(payload) };
    case "ownership_rejected":
      return { title: `رد نوشتن: ${p.path}`, detail: json(payload) };
    case "ownership_granted":
      return { title: `گرفتن مالکیت ${p.path}`, detail: null };
    case "format_error":
      return { title: "پاسخ با قالب نادرست", detail: p.error };
    case "api_error":
      return { title: "خطای API", detail: p.error };
    case "claim_mismatch":
      return { title: `گزارش نادرست از ${p.peer}`, detail: `claimed: ${p.claimed}\nmeasured: ${p.measured}` };
    case "checkpoint":
      return { title: `نقطهٔ ثبت ${p.checkpoint_id}`, detail: json(payload) };
    case "change_injected":
      return { title: `تزریق تغییر نیازمندی: ${p.spec}`, detail: null };
    case "run_end":
      return { title: `پایان اجرا: ${p.reason}`, detail: null };
    case "tool_call":
      return describeTool(payload, v);
    default:
      return { title: type, detail: json(payload) };
  }
}

function describeTool(payload: Record<string, unknown>, v: string): { title: string; detail: string | null } {
  const p = payload as Record<string, string>;
  if (p.tool === "file_write") return { title: `نوشتن ${p.path}${v}`, detail: null };
  if (p.tool === "run_public_tests") {
    const kinds = (payload.detected_error_types as string[]).map((kind) => `\n${kind}`).join("");
    return {
      title: `اجرای تست‌ها: ${p.passed} قبول، ${Number(p.failed) + Number(p.errors)} رد`,
      detail: `passed ${p.passed} · failed ${p.failed} · errors ${p.errors}${kinds}`,
    };
  }
  if (p.tool === "contract_inspect") return { title: "بررسی امضای متدها", detail: json(payload) };
  return { title: String(p.tool), detail: json(payload) };
}

function json(value: unknown): string {
  return JSON.stringify(value, null, 2);
}
