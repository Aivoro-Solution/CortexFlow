import { SITE } from "../config";

export async function GET() {
  const body = `# CortexFlow — AI search crawlers explicitly welcome (2026-12-19).
# ChatGPT search reads OAI-SearchBot; Gemini grounding reads Google-Extended.
# Blocking either removes the site from that AI answer surface.
User-agent: OAI-SearchBot
Allow: /

User-agent: ChatGPT-User
Allow: /

User-agent: GPTBot
Allow: /

User-agent: Google-Extended
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: Perplexity-User
Allow: /

User-agent: ClaudeBot
Allow: /

User-agent: Bingbot
Allow: /

User-agent: *
Allow: /
Disallow: /api/

Sitemap: ${new URL("sitemap-index.xml", SITE.url).toString()}
`;
  return new Response(body, {
    headers: { "Content-Type": "text/plain; charset=utf-8" },
  });
}
