# DESIGN.md — nanodx.app vision and design system

Decided with George on 2026-12-07. Read this before any UI work.

## Vision
nanodx.app is NanoDx's private competitive-intelligence command center. It is for NanoDx only
and will never be sold, but it should look and feel like a million-dollar product.
**The one moment it must nail: the morning check-in.** Anyone opens it (or the email) and within 30 seconds
knows what changed overnight and whether it matters to NanoDx.

### Who uses it, and what each needs
| Who | Needs | Where |
|---|---|---|
| CEO / leadership | What changed, why it matters, what to do | Phone, email, laptop |
| Sales / commercial | Battlecard + talk track for a competitor, fast | Phone, laptop |
| Board / investors | Polished landscape view to present | Big screen |
| Regulatory / R&D | FDA filings, trials, publications, patents with links | Laptop |

### Surfaces (all four are first-class)
- **Phone**: the "Today" check-in must work one-handed at 390 px.
- **Laptop**: full dashboard.
- **Email digest**: is the check-in for many people. It must look as polished as the site and match it.
- **Big screen / presenting**: a presentation mode (key `P`) for meetings, with large type, no chrome and auto-advancing panels.

## Look: dark liquid glass on black
- **Base:** true black (#000) with the existing blue-to-mint brand waves moving slowly behind everything.
- **Glass panels:** translucent, frosted cards that float over the waves.
  - `background: rgba(255,255,255,0.06)` to `0.10`, `backdrop-filter: blur(24px) saturate(160%)`
  - a 1 px inner highlight border (`rgba(255,255,255,0.14)`), with a brighter top edge to suggest light catching the glass
  - a soft outer shadow and, on hover, a subtle specular sheen that follows the pointer
  - a fallback for browsers without backdrop-filter: solid `#0d1117` cards
- **High contrast:** body text is white at 92% or more, secondary text at no less than 70%, and everything meets WCAG AA contrast.
  Never put grey-on-glass text that fails contrast. The brand gradient is used for accents, numbers and key words, not body text.
- **Type:** keep the current sans. Headline numbers are large and tight. Use sentence case throughout.
- **Motion:** slow and calm. Respect `prefers-reduced-motion` (stop the waves and use no sheen).
- **No generic look:** no stock dashboard templates, no default chart styling, no emoji as icons.

## Custom art (original, drawn as inline SVG)
All art is original and lives as SVG in the code. It is never copied from other companies' logos or artwork.
1. **Scientific motifs:** fine-line neurons, a brain outline, a blood droplet, biomarker molecules
   (GFAP/UCH-L1 drawn as abstract protein ribbons), and a capillary fingerstick. Use them as faint background
   linework in headers and section breaks, drawn in the brand gradient at low opacity.
2. **Competitor emblems:** one original abstract emblem per competitor, generated from a
   consistent system (shape plus pattern plus color, derived from their category and technology: blood test,
   EEG, near-infrared, biosensor). These are NOT their real logos and must not resemble them. They replace the letter initials.
3. **Data as art:** the competitive landscape map and charts are drawn as glowing, flowing
   visuals (luminous nodes, gradient strokes, soft glow) that remain accurate and readable,
   with axes and labels where needed.
4. **Empty states:** small line illustrations for "no activity yet", loading and errors.

## The "Today" check-in (the first screen after login)
Top to bottom:
1. Greeting and date, plus a one-line status ("12 new signals, 2 that matter").
2. **What matters:** up to 3 AI-ranked items, each with a one-sentence "why it matters to NanoDx"
   and a threat level (high/medium/low) for each.
3. **Everything new since your last visit**, grouped by competitor, collapsed by default.
4. **Upcoming:** FDA decision dates, trial completions, earnings and conferences in the next 30 days.
If nothing important happened, say so plainly ("Quiet night. Nothing that changes the picture.").

## What counts as "high threat" (top billing on Today, triggers an instant alert)
A direct competitor's TBI or point-of-care news in any of these areas:
1. **FDA clearance or approval** (510(k), De Novo, PMA, Breakthrough designation).
2. **Funding or acquisitions:** large raises, mergers, partnerships with major diagnostics or pharma players.
3. **Clinical data:** new trial results or publications on GFAP, UCH-L1 or comparable TBI biomarkers.
4. **Commercial wins:** hospital, EMS or military contracts, distribution deals, reimbursement codes (for example CPT 0570U).
Anything else is medium or low and appears in the digest, not as an alert.
The numbered list above is read by the monitor (`high_threat_definition`) and shown on Help. Rules under `alert_rules` in competitors.yaml can raise an item to high or keep it in the digest; an item that no rule matches follows this definition.

## Email cadence
- A **daily digest** each weekday morning (the email version of Today).
- **Instant alerts** for high-threat items only, and never more than one email per item.
- The Monday weekly review continues as part of the Monday digest.

## Intro
The full intro animation and music play on a visitor's **first visit only**. After that, visitors go straight to Today,
with a "replay intro" link in the footer.

## AI
The budget is up to $100–200/month, so use it to make the product smart, with a hard cost cap per run and per month.
- Use the strongest available model for the morning brief and the "why it matters" lines.
- Use a cheaper model for relevance triage of every new item (this is the second noise filter, after the rules).
- Run weekly battlecard refreshes for direct competitors.
- Never publish strategy content to the public repo (see CLAUDE.md). Once the site is behind a login,
  strategy can be shown on the private site.

## Privacy
nanodx.app requires a company login: approved NanoDx emails plus invited board members.
Planned approach: Cloudflare Pages + Cloudflare Access, with a private repo.
