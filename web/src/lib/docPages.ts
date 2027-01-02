export type DocPage = { slug: string; title: string; group: string };

/** Reading order: first from the whole to the parts, then from the parts up to the whole. */
export const DOC_PAGES: DocPage[] = [
  { slug: "", title: "نقشهٔ راه مطالعه", group: "از بالا به پایین" },
  { slug: "story", title: "داستان از صفر", group: "از بالا به پایین" },
  { slug: "assignment", title: "تمرین چه می‌خواهد", group: "از بالا به پایین" },
  { slug: "teams", title: "سه تیم، سه روش همکاری", group: "از بالا به پایین" },
  { slug: "architecture", title: "معماری کد در چند شکل", group: "از بالا به پایین" },
  { slug: "code-map", title: "نقشهٔ فایل به فایل", group: "از بالا به پایین" },
  { slug: "results", title: "نتایج و معنای آن‌ها", group: "از بالا به پایین" },
  { slug: "python", title: "پایتونی که لازم داریم", group: "از پایین به بالا" },
  { slug: "core-actions", title: "هستهٔ ۱: زبان مشترک و میز کار", group: "از پایین به بالا" },
  { slug: "core-agent", title: "هستهٔ ۲: عامل، پرامپت و تحویل", group: "از پایین به بالا" },
  { slug: "llm", title: "لایهٔ مدل زبانی", group: "از پایین به بالا" },
  { slug: "architectures", title: "کد معماری‌های A و B و C", group: "از پایین به بالا" },
  { slug: "bonus", title: "کد بخش‌های امتیازی", group: "از پایین به بالا" },
  { slug: "experiments", title: "اجرای آزمایش و ارزیابی", group: "از پایین به بالا" },
  { slug: "tests", title: "تست‌ها و Offline Gate", group: "از پایین به بالا" },
  { slug: "walkthrough", title: "یک اجرای واقعی، قدم به قدم", group: "از پایین به بالا" },
  { slug: "around", title: "کنار هسته: گزارش، شکل‌ها و سایت", group: "آمادگی ارائه" },
  { slug: "infrastructure", title: "زیرساخت: مدل، سرور و ابزارها", group: "آمادگی ارائه" },
  { slug: "oral-exam", title: "پرسش‌های احتمالی ارائه", group: "آمادگی ارائه" },
];
