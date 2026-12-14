import { readFile } from "node:fs/promises";
import path from "node:path";

import { hasResearchAccess } from "@/lib/research-gate";

export const dynamic = "force-dynamic";

/** The pages of research #2, served exactly as they were generated. */
const PAGES = new Set([
  "stadiu.html",
  "raport.html",
  "programe_cartografiere.html",
  "microparcele.html",
]);

export async function GET(
  request: Request,
  context: { params: Promise<{ page: string }> },
): Promise<Response> {
  const { page } = await context.params;
  if (!PAGES.has(page)) {
    return new Response("Not found", { status: 404 });
  }
  if (!(await hasResearchAccess())) {
    return Response.redirect(new URL("/research", request.url), 303);
  }
  const html = await readFile(path.join(process.cwd(), "research-pages", "2", page));
  return new Response(html, {
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "private, no-store",
      "X-Content-Type-Options": "nosniff",
      "X-Robots-Tag": "noindex, nofollow",
    },
  });
}
