# wave-accessibility-audit

WAVE-style web accessibility audit skill for Cursor (and standalone CLI).

Scans every page segment (header, nav, main, carousels, modals, forms, footer — including hidden content) for WCAG 2.2 issues using a WAVE-aligned rule engine plus axe-core. Reports **Errors**, **Contrast Errors**, **Alerts**, Features, Structure, and ARIA counts.

## Features

- **WAVE-aligned contrast** — tests solid CSS fallbacks under background images/gradients (AA 4.5:1 / 3:1), including button fills
- **Alerts / warnings** — suspicious alt, missing fieldset, skipped headings, redundant links, PDF links, accesskey, and more
- **Styles ON + Styles OFF** — mirrors WAVE’s “disable styles to view elements” pass
- **Segment grouping** — maps findings to header/footer/carousel/etc. for template fixes
- **axe-core cross-check** — axe-core 4.14.x WCAG 2.2 A/AA violations alongside the WAVE-style scanner

## Install as a Cursor skill

Copy this repository into your Cursor skills folder:

```text
~/.cursor/skills/wave-accessibility-audit/
```

Or clone:

```bash
git clone https://github.com/prabi82/web-accessability-audit.git ~/.cursor/skills/wave-accessibility-audit
```

Then ask Cursor to run a WAVE-style accessibility audit on a URL.

## CLI usage

```bash
cd scripts
pip install -r requirements.txt
playwright install chromium

# Styles ON + Styles OFF (default)
python a11y_audit.py --url https://example.com/ --output ./a11y-out

# Styles ON only
python a11y_audit.py --url https://example.com/ --no-styles-off

# Sitemap sample
python a11y_audit.py --url https://example.com/ --sitemap --max-urls 25 --output ./a11y-out
```

Outputs under `a11y-out/A11Y-AUDIT-<timestamp>/`:

| File | Purpose |
|------|---------|
| `A11Y-AUDIT-REPORT.md` | Human-readable report |
| `findings.csv` | Spreadsheet of errors/contrast/alerts |
| `results.json` | Full machine-readable results |

## Layout

```text
SKILL.md                 Cursor skill instructions
REPORT-TEMPLATE.md       Client report skeleton
scripts/a11y_audit.py    Scanner CLI
scripts/requirements.txt
scripts/sites.example.json
references/wave-rules-catalog.md
references/audit-landscape.md   Standards, policy deadlines, tool versions (dated)
```

## Notes

- Automated scanning finds roughly a third of WCAG issues. This does **not** certify compliance.
- AIM estimate in the report is a heuristic density score, not WebAIM’s proprietary AIM score.
- Site “grayscale / Colors for everyone” widgets do not clear WAVE contrast failures.

## License

Use and adapt for accessibility remediation projects.
