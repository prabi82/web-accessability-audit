---
name: wave-accessibility-audit
description: >-
  WAVE-style comprehensive web accessibility audit with WAVE-aligned contrast
  detection (solid CSS fallback under background images, button fills, AA
  4.5:1 / 3:1). Scans every segment of a page (header, nav, main, carousels,
  modals, forms, footer — including hidden content) for WCAG 2.2 failures using
  a WAVE rule engine plus axe-core, and generates a detailed segment-grouped
  report with Errors, Contrast Errors, Alerts, Features, Structure, and ARIA
  counts. Use when asked to audit accessibility, run a WAVE-like scan, check
  WCAG/508 compliance, find contrast/alt-text/label/ARIA issues, reconcile a
  wave.webaim.org report, or make a portal usable for disabled users.
---

# wave-accessibility-audit — segment-by-segment WCAG scan

Replicates how WAVE (wave.webaim.org) evaluates a page, then goes deeper:
every finding is attributed to its **page segment** so fixes map directly to
template files (header partial, footer partial, carousel component, etc.).

## How WAVE analyzes a page (the model this skill follows)

WAVE classifies everything it finds into six categories:

| Category | Icon color | Meaning | Action |
| --- | --- | --- | --- |
| **Errors** | Red | Definite WCAG failures that block disabled users (missing alt, empty link/button, missing label, broken ARIA ref, missing lang/title) | Must fix |
| **Contrast Errors** | Red/white | Text below WCAG AA ratio — 4.5:1 normal, 3:1 large (≥24px, or ≥18.66px bold) | Must fix |
| **Alerts** | Yellow | Possible issues needing human judgment (suspicious alt, skipped heading, "click here" links, PDF links, tabindex>0, small text) | Review each |
| **Features** | Green | Accessibility done right (alt present, labels, skip links, lang) | Verify correctness |
| **Structure** | Blue | Headings h1–h6, lists, landmarks (header/nav/main/footer), tables | Verify logical order |
| **ARIA** | Purple | All ARIA usage — helps when correct, **harms when wrong** | Manual review |

Key WAVE behaviors this skill reproduces:

1. **Hidden content is scanned too** — dropdown menus, offcanvas panels, tab
   panels, carousel clones. These are revealed to users eventually, so their
   issues count (findings are tagged `hidden` for triage).
2. **Every element is evaluated** — not just the visible viewport.
3. **Contrast detection is WAVE-aligned (solid CSS fallback)** — see below.
4. **Errors ≠ compliance** — zero errors does not mean accessible; alerts and
   ARIA still need human review. Never certify compliance from this scan alone.

### Contrast detection (must match WAVE “Very low contrast”)

WAVE / WCAG 1.4.3 require that when text sits on a **background-image or
gradient**, the author still defines a **solid `background-color`** that
passes AA when the image is disabled. WAVE therefore:

| Step | Behavior |
| --- | --- |
| Resolve FG | Computed `color` (alpha-blended onto bg if translucent) |
| Resolve BG | Walk ancestors; **alpha-blend** translucent backgrounds; **ignore image pixels** |
| Image present? | Still test the solid fallback — if it fails AA, count a **Contrast Error** |
| Thresholds | Normal text **4.5:1**; large text (≥24px or ≥18.66px bold) **3:1** |
| Controls | Also check `button` / submit `input` **color vs own background-color** |

This skill emits:

| Rule | When |
| --- | --- |
| `contrast` | Confirmed ratio failure against solid fallback (counts in **Contrast Errors**) |
| `contrast_manual` | Solid fallback **passes**, but a bg-image/gradient is present — human should verify the rendered photo/overlay |

**Do not** treat site “grayscale / Colors for everyone” toggles as fixing contrast.
Those usually apply `filter: grayscale()` only; WAVE tests the **default** page
with styles on, and grayscale does not change luminance ratios.

**Common false “0 contrast” bug (fixed):** short-circuiting to `contrast_manual`
whenever `background-image` is set, without testing the solid fallback — that
missed white text on white/light cards (WAVE still reports ~1:1).

Full rule catalog (109 WAVE rules with What/Why/Fix/WCAG mapping):
[references/wave-rules-catalog.md](references/wave-rules-catalog.md)

## Why it matters to disabled users

| Issue | Who it blocks | How |
| --- | --- | --- |
| Missing alt / empty link / empty button | Blind screen-reader users | Announced as "link"/"button" with no purpose |
| Missing form label | Screen reader + voice control | Field purpose unknown; can't target by name |
| Low contrast | Low vision, color-blind, elderly, sunlight | Text unreadable |
| Broken ARIA reference | Screen readers | Points to nothing → silent or wrong announcement |
| Skipped headings / no landmarks | Screen readers | Heading/landmark navigation breaks |
| tabindex>0 / focus traps | Keyboard-only, motor-impaired | Illogical or impossible navigation |
| Missing lang | Screen readers | Wrong pronunciation engine |

## Alerts / warnings (WAVE yellow) — detected by this skill

| WAVE alert | Rule id | Detection |
| --- | --- | --- |
| Suspicious alternative text | `alt_suspicious` | Vague alts: `arrow`, `icon`, filename extensions, etc. |
| Missing fieldset | `fieldset_missing` | 2+ radios/checkboxes sharing `name` outside `<fieldset>` |
| Skipped heading level | `heading_skipped` | e.g. `h1` → `h5` (includes menu/offcanvas headings) |
| Redundant link | `link_redundant` | Adjacent duplicates **or** 2+ same-href links in one card/slide |
| Link to PDF document | `link_pdf` | `href` ends with `.pdf` (+ Word/Excel/PPT variants) |
| Accesskey | `accesskey` | Any `[accesskey]` (WAVE always warns — may clash with AT) |
| Suspicious link text | `link_suspicious` | “click here”, “read more”, etc. |
| Positive tabindex | `tabindex` | `tabindex > 0` |

Also reported when present: `h1_missing`, `heading_missing`, `alt_long`, `text_small`, `noscript`, …

### WAVE “Styles: OFF” (disable styles to view elements)

WAVE’s sidebar **Styles** toggle turns author CSS off so icons/structure are
easier to see and CSS-hidden content is exposed. This skill **mirrors that**:

1. **Pass 1 — Styles ON** (default): Errors + **Contrast** + Alerts  
2. **Pass 2 — Styles OFF** (default on): disable stylesheets, re-scan Errors/Alerts  
   (contrast skipped — needs computed colors). New hits tagged `[styles=off]`.

```bash
# Default: Styles ON + Styles OFF
python a11y_audit.py --url https://example.com/ --output ./a11y-out

# Styles ON only (faster)
python a11y_audit.py --url https://example.com/ --no-styles-off
```

When reconciling a WAVE screenshot: if WAVE says to disable styles to view an
element, check findings marked `*(styles off)*` / `[styles=off]` in the report.

## Quick start

```bash
cd ~/.cursor/skills/wave-accessibility-audit/scripts
pip install -r requirements.txt   # playwright
playwright install chromium

# Single page (Styles ON + OFF)
python a11y_audit.py --url https://example.com/ --output ./a11y-out

# Homepage + sitemap pages (capped)
python a11y_audit.py --url https://example.com/ --sitemap --max-urls 25 --output ./a11y-out

# Mobile viewport
python a11y_audit.py --url https://example.com/ --mobile --output ./a11y-out

# Config file (repeatable runs)
python a11y_audit.py --config sites.example.json
```

## Workflow (agent checklist)

```
wave-accessibility-audit progress:
- [ ] 1. Confirm target URL(s); scan the SAME locale/URL the user's WAVE report used
- [ ] 2. Run a11y_audit.py (desktop; Styles ON+OFF by default; add --mobile if needed)
- [ ] 3. Read A11Y-AUDIT-REPORT.md — Errors, Contrast, then Alerts breakdown
- [ ] 4. For contrast: use fg/bg hex in `detail` + segment → template/CSS
- [ ] 5. For alerts: map fieldset/PDF/redundant/heading/alt/accesskey → templates
- [ ] 6. If WAVE said “disable styles”, check `[styles=off]` findings
- [ ] 7. Comparison table vs user’s WAVE report; offer to implement fixes
- [ ] 8. Re-run; diff Errors + Contrast + Alerts
```

**Step 4 matters most**: the report groups findings by segment
(`header`, `nav`, `footer`, `carousel#x`, `modal/offcanvas#y`, `form`, `section.z`)
precisely so you can grep the codebase for the matching partial/component and
fix the template once instead of per-page.

## Matching against a user's WAVE report

Production WAVE (extension and wave.webaim.org) is on **3.3.x** (3.3.4.0 as of late 2026).
Since 3.3.0 it supports **retest without a full page reload**; since **3.3.4** it
evaluates **Shadow DOM** more completely than this Playwright scanner (light DOM only).
WAVE’s sidebar **AIM Score** (0–10) is WebAIM’s automated formula tied to the Million
dataset—not the `aim_estimate` in our reports (density heuristic only).

WAVE numbers rarely match other tools 1:1. When reconciling:

| Mismatch | Cause |
| --- | --- |
| Contrast count vs WAVE | Compare our **`contrast` (confirmed)** column to WAVE’s Contrast Errors. `contrast_manual` is extra (image present but solid fallback OK). Detail strings include `fg=#… bg=#…` hex for side-by-side checks |
| Different empty-link counts | WAVE counts hidden duplicates (mobile menu clones); filter findings by `hidden` flag to reconcile |
| Different URL | WAVE report URLs like `example.com` resolve to the default locale — scan that exact URL, not `/en` |
| Alerts differ | WAVE alert heuristics are proprietary; treat category totals as approximate, element-level findings as exact |
| User enabled grayscale/contrast widget | Re-scan with a fresh profile / no a11y widget; WAVE always uses default styles |

Present reconciliation as: WAVE contrast count | our `contrast` | our `contrast_manual` | verdict.

## Output artifacts

Written to `{output}/A11Y-AUDIT-{run_id}/`:

| File | Purpose |
| --- | --- |
| `A11Y-AUDIT-REPORT.md` | Site summary, top rules, per-page per-segment findings, remediation priority |
| `findings.csv` | One row per error/contrast/alert (url, category, rule, segment, selector, hidden, detail) |
| `results.json` | Full machine-readable results incl. features/structure/ARIA counts and axe raw |

The report's **AIM estimate** is a weighted issue-density heuristic
(10 = clean) — clearly labeled as an estimate, NOT WebAIM's proprietary AIM Score.
Use it only for before/after comparison on the same site. For population context,
the **WebAIM Million 2026** study (Feb 2026) found **56.1** mean WAVE errors per
home page (up from 51 in 2025); 96% of top-six failure types are contrast, alt,
labels, empty links/buttons, and document language—see
[references/audit-landscape.md](references/audit-landscape.md).

## Interpreting results → fixes

Common findings and the standard remediation (details per rule in
[references/wave-rules-catalog.md](references/wave-rules-catalog.md)):

| Rule | Fix |
| --- | --- |
| `alt_missing` | `alt="description"`, or `alt=""` + `role="presentation"` if decorative |
| `link_empty` | Add visible text or `aria-label` to icon-only links |
| `button_empty` | `aria-label` on icon buttons, carousel dots (`aria-label="Slide 2 of 5"`) |
| `label_missing` / `select_missing_label` | `<label for>`, wrapped label, or `aria-label` |
| `aria_reference_broken` | Create the missing `id`, or switch to `aria-label` |
| `contrast` | Raise ratio in `detail` (hex fg/bg). If detail mentions background-image: set a **dark solid `background-color` fallback** under the image (and/or opaque scrim). Darken button fills below 4.5:1 |
| `contrast_manual` | Solid fallback already OK — verify real photo/overlay; add stronger scrim if text still hard to read |
| `heading_skipped` / `h1_missing` | Restructure heading levels; exactly one `<h1>` per page |
| `title_invalid` / `language_missing` | Set `<title>` and `<html lang>` per locale |
| `tabindex` (>0) | Remove positive tabindex; rely on DOM order |
| `link_suspicious` | Rewrite "click here" → descriptive text |
| `link_pdf` etc. | Note format in link text: "Annual report (PDF)" |
| `alt_suspicious` | Decorative → `alt=""`; otherwise describe purpose (not “arrow”) |
| `fieldset_missing` | Wrap radio/checkbox group in `<fieldset><legend>…</legend>…` |
| `heading_skipped` | Change `h5` → `h2` (or insert missing levels) after the page `h1` |
| `link_redundant` | One link per card/slide (drop extra stretched-link or title link) |
| `accesskey` | Remove `accesskey`, or document conflicts; WAVE will still warn if kept |

## Limits (state these in every report)

- **Conformance claims:** WCAG **2.2** is this skill’s technical baseline. **ADA Title II**
  (US state/local government) currently requires **WCAG 2.1** AA through **April 2027/2028**
  (population-dependent; deadlines extended April 2026). Meeting 2.2 AA implies 2.1 AA, but
  government deliverables should name the cited WCAG version. **WCAG 3** and **ARIA 1.3** are
  drafts—not audit targets yet. For **EU EAA** work, regulators and courts have also acted on
  missing **accessibility statements/information** in 2026—automated page scans do not replace
  those obligations. See [references/audit-landscape.md](references/audit-landscape.md).
- Automated scan ≈ 30–40% of WCAG; keyboard flows, focus order, screen-reader
  semantics, captions, and cognitive load need manual testing.
- Confirmed contrast matches WAVE’s solid-fallback model; actual readability
  over busy photos still needs eyes (`contrast_manual`).
- CSS `filter` (grayscale), mix-blend-mode, and text-shadow are not fully
  simulated — same limits as WAVE.
- ARIA *counts* are informational — correctness needs manual review.
- Never claim "WCAG compliant" from this scan; report "no automated failures
  detected" plus the manual-test checklist.

## Additional resources

- Full WAVE rule catalog (What/Why/Fix/WCAG per rule): [references/wave-rules-catalog.md](references/wave-rules-catalog.md)
- Standards, EU/US policy deadlines, tool versions, Million benchmarks: [references/audit-landscape.md](references/audit-landscape.md)
- Report skeleton for client deliverables: [REPORT-TEMPLATE.md](REPORT-TEMPLATE.md)
