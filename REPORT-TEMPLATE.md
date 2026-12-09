# Accessibility Audit — {{SITE}} ({{RUN_ID}})

| Field | Value |
|-------|-------|
| Date | {{DATE}} |
| Pages scanned | {{PAGE_COUNT}} |
| Method | WAVE-style rule engine + axe-core 4.14.x (WCAG 2.2 A/AA), all segments incl. hidden content |
| Viewports | {{VIEWPORTS}} |

## Executive summary

{{ONE_PARAGRAPH: overall accessibility posture, biggest blockers for disabled users, whether issues are template-level (site-wide) or page-specific}}

## Category totals

| Category | Count | Meaning |
|----------|------:|---------|
| Errors | {{E}} | Definite WCAG failures — must fix |
| Contrast errors | {{C}} | Below AA vs solid CSS fallback (WAVE-aligned) — must fix; see also Contrast (manual) for image overlays |
| Alerts | {{A}} | Need human review |
| Features | {{F}} | Good practices present |
| Structure | {{S}} | Landmarks/headings/lists |
| ARIA | {{R}} | ARIA usage (verify correctness) |

## Comparison with WAVE (if user provided a WAVE report)

| WAVE category | WAVE count | Our confirmed | Our manual-review | Notes |
|---------------|-----------:|--------------:|------------------:|-------|
| {{ROWS}} |

## Alerts / warnings (WAVE yellow)

| WAVE alert | Count | Action |
|------------|------:|--------|
| {{ALERT_ROWS: e.g. link_pdf | 15 | Add “(PDF)” to link text}} |

Styles OFF pass: {{YES/NO}} — extras tagged `[styles=off]`.

## Findings by segment → template file

| Segment | Errors | Contrast | Alerts | Likely template file | Fix |
|---------|-------:|---------:|-------:|----------------------|-----|
| {{SEGMENT_ROWS: e.g. footer | 4 | 3 | 1 | resources/views/includes/footer.blade.php | alt on logo, aria-label + contrast on progress bars}} |

## Detailed findings

{{PER_PAGE: for each page, per segment, list rule / selector / detail / fix}}

## Impact on disabled users

{{MAP top issues to affected groups: screen readers, keyboard-only, low vision}}

## Remediation plan

1. **P1 — Errors** ({{n}} items, ~{{n}} template files): {{list}}
2. **P2 — Contrast** ({{n}} items): {{list}}
3. **P3 — Alerts worth fixing**: {{list}}
4. **Manual testing required**: keyboard walkthrough, screen reader (NVDA/VoiceOver) on key flows, zoom 200%, contrast check of text over images.

## Re-test criteria

Re-run the audit after fixes; target: 0 errors, 0 confirmed contrast failures, alerts triaged.

## Disclaimer

Automated scanning detects roughly a third of WCAG requirements. This report does not certify compliance; manual assistive-technology testing is required for conformance claims. **Name the applicable standard explicitly** (e.g. WCAG 2.2 AA for general EU/private-sector work targeting EN 301 549 V4.1.1; WCAG 2.1 AA for US ADA Title II state/local government through 2027–2028; Section 508 / WCAG 2.0 AA for US federal ICT). European Accessibility Act obligations apply from 28 June 2025 for in-scope products and services in the EU.
