// A tiny static server for the exported site (`out/`), so that no extra package is needed.
import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer } from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), "out");
const PORT = Number(process.env.PORT ?? 3003);
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8", ".ico": "image/x-icon", ".pdf": "application/pdf" };

createServer((request, response) => {
  const url = decodeURIComponent(new URL(request.url ?? "/", "http://localhost").pathname);
  let file = path.join(ROOT, url);
  if (file.startsWith(ROOT) && existsSync(file) && statSync(file).isDirectory()) file = path.join(file, "index.html");
  const found = file.startsWith(ROOT) && existsSync(file);
  if (!found) file = path.join(ROOT, "404.html");
  response.writeHead(found ? 200 : 404, { "Content-Type": TYPES[path.extname(file)] ?? "application/octet-stream" });
  createReadStream(file).pipe(response);
}).listen(PORT, "127.0.0.1", () => console.log(`http://localhost:${PORT}`));
