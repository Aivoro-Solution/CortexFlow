---
title: "Gemini Skills Update: Audit Your Gems Before March"
description: "Google's Gemini skills update replaced Gems for personal accounts on Dec 17. Audit files, tools and sharing before Workspace moves in March 2027."
date: 2027-01-02
category: news
tags: ["gemini", "google", "skills", "workspace", "n8n"]
draft: false
featured: false
image: "/og/gemini-gems-to-skills-migration-audit-n8n-pattern.webp"
---

Google's Gemini skills update already removed Gems from personal accounts on December 17, 2026, and Workspace business, enterprise and non-profit accounts follow in March 2027. If your team still runs Gems at work, the useful move is not to wait for automatic conversion: audit each Gem's files, tools and sharing now, while you can still download what will not carry over.

"Google gemini ai skills update" rose +4,800% as a rising related query for "Gemini" in the US over the past 7 days in Google Trends this evening, second only to a Breakout watch-data query. That is searchers discovering a migration that, for personal accounts, already happened. We have written about [skills replacing MCP tool lists](/blog/skills-over-mcp-n8n-skills-hub-preview/) before; this time Google is replacing its own custom-assistant format, and the losses are in the fine print.

## What changed in the Gemini skills update?

A Gem was a standalone custom assistant you opened in its own chat. A skill is reusable instructions you invoke inside any chat by typing `/` (soon `@`) plus its name, Google can apply automatically when it judges the skill relevant, and you can stack several skills in one conversation, per [Google's transition help page](https://support.google.com/gemini/answer/18560919).

The timeline is split by account type. Personal accounts aged 18+ saw Gems turn read-only on November 17, 2026 and removed on December 17, 2026. Workspace business, enterprise and non-profit accounts move in March 2027, education accounts in June 2027, and Opal plus Gems by Google Labs went away in November without migrating. Skills are available to adults signed in to a personal Google Account, with work and school expansion still rolling out. [Vrow Lab's December 29 read of Google's help pages](https://vrowlab.com/en/posts/gemini-gems-to-skills-migration-limits/) adds the limits Google's summary buries: unlimited skills created, but only 100 active at once, and relevance judged from the name and description (capped at 1,024 characters) before full instructions load.

![Fig 1 — The skill press: Gem cards ride a conveyor through the migration gate while the lit card is stopped for inspection. Notice the gate, not the card, decides what passes — personal Gems were removed December 17, 2026, Workspace follows in March 2027, each skill holds at most 100 MB of files, and only 100 skills can be active at once.](/figures/gemini-gems-to-skills-migration-audit-n8n-pattern-skill-press.svg)

## What does automatic conversion drop?

Files, mostly — and it drops them silently. Google says a skill holds up to 100 MB of files; if a Gem is larger, the largest files are removed first until it fits. GitHub files, audio, video, legacy Office formats (.doc, .xls, .ppt) and archives (.zip, .tar, .7z, .rar, .gz, .tgz) do not migrate at all. Sharing permissions do carry over, and Gems shared with you arrive inactive under "All" for review.

Tools drop too. Skills work with Connected Apps such as Workspace apps, but not yet with Canvas, Deep Research, Guided learning, video creation or music creation. A Gem whose whole value was "research this, then draft in Canvas" converts into instructions that can do neither step. There is also no per-skill chat history page; skill chats land in the normal side panel, so the thread archaeology many teams rely on disappears.

Here is the audit we would run, scored per Gem — points are ours, computed for this article, not a Google standard:

| Gem profile | Files at risk | Tool dependence | Sharing | Migration risk |
|---|---|---|---|---|
| Writing-style Gem, 2 PDFs, 8 MB | None | None | Just you | 1 — converts cleanly |
| Support Gem, 140 MB of docs | Largest files trimmed | None | Team of 12 | 7 — download and split |
| Research Gem, Deep Research + Canvas | None | Both unsupported | Team of 5 | 9 — rebuild outside skills |
| Media Gem, audio + video refs | All media dropped | Video creation unsupported | Just you | 8 — archive files now |
| Shared ops Gem, .xls + .zip attached | Both types dropped | Connected Apps OK | Org-wide | 6 — convert formats first |

Score each Gem on files at risk, unsupported tools and sharing breadth. Anything at 6+ gets a manual rebuild before March; below that, automatic conversion is probably fine. The same discipline applies to your own stack — our [Obsidian agent-skills vault pattern](/blog/obsidian-agent-skills-n8n-vault-automation/) keeps skill instructions as files you own, which is exactly the property a forced migration tests.

## How do I audit my Gems before the March deadline?

Work in this order, because each step protects the next:

1. **Inventory every Gem.** Owner, purpose, last used, who it is shared with. Gems nobody has opened in 90 days do not need migrating; they need deleting.
2. **Download knowledge files now.** For Workspace accounts the files are still reachable; after removal they are not. Convert .doc/.xls/.ppt to .docx/.xlsx/.pptx and unpack archives into supported files.
3. **Check the 100 MB cap per Gem.** Split oversized knowledge bases into two skills with sharper descriptions rather than letting Google trim largest-first.
4. **Flag unsupported-tool Gems.** Canvas, Deep Research, Guided learning and media creation workflows need a new home — an n8n workflow, a doc template, or a manual step. Do not let them convert into hollow instructions.
5. **Rewrite descriptions as triggers.** Gemini judges relevance from name and description alone, so "helper" fails where "Use when drafting a support reply from a ticket thread" works. Keep names lowercase and hyphenated.
6. **Gate the rebuilt workflow.** If a converted skill feeds an automation that sends, posts or pays, put a human approval step in front of the write. Our [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) implements that pattern with scoped credentials and a receipt log.

Honest limits: we verified this against Google's official transition page and a December 29 analysis of its help pages, both read directly, but we have not migrated a Workspace tenant ourselves — pattern-verified, not live-tested. Google's own docs still disagree on Drive files and sharing between the consumer and Workspace help pages, and the March date is a month, not a day. Treat "automatic" as "unreviewed" until you have opened each converted skill and rerun a real task through it. This is also a different risk from this morning's [Gemini code-theft credential audit](/blog/gemini-4-code-theft-n8n-credential-audit-pattern/): there the danger was one key reaching too much; here it is a platform quietly reaching into your files and removing some.

## FAQ

### Where did my Gemini Gems go?

For personal accounts aged 18+, Gems became read-only on November 17, 2026 and were removed on December 17, 2026. Google automatically recreated them as skills; look under Customize, then Skills, and invoke one by typing `/` plus its name in any chat. Workspace accounts keep Gems until March 2027.

### Will my Gem files survive conversion to a skill?

Supported files up to 100 MB total carry over, and sharing permissions transfer. GitHub files, audio, video, legacy .doc/.xls/.ppt files and archives do not migrate, and oversized Gems lose their largest files first. Download anything at risk before your account's removal date, not after.

### Do Gemini skills work with Deep Research or Canvas?

Not yet. Google lists Canvas, Deep Research, Guided learning, video creation and music creation as unsupported with skills, while Connected Apps such as Workspace apps do work. A Gem built on those tools needs rebuilding elsewhere; its instructions alone will convert, but the workflow will not.

## Key Takeaways

1. **Personal Gems are already gone** — removed December 17, 2026; Workspace follows in March 2027, education in June 2027.
2. **Conversion drops files silently** — 100 MB cap, largest-first trimming, and whole file types excluded.
3. **Unsupported tools hollow out Gems** — Canvas and Deep Research workflows need a new home before March.
4. **Descriptions are the trigger** — relevance is judged from name and description, capped at 1,024 characters, with 100 active skills maximum.

Next step: export your Gem inventory this week and score each one with the table above. The March deadline is close enough that "automatic" should be a fallback, not the plan.
