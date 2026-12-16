# Accessibility audit landscape (December 2026)

Quick reference for interpreting WAVE-style scan results against current standards, tools, and policy. All claims link to primary sources; refresh this note when major versions or deadlines change.

## Standards baseline (what this skill tests)

| Baseline | Status | Notes |
| --- | --- | --- |
| **WCAG 2.2** A/AA | W3C Recommendation | Primary mapping for WAVE errors and axe `wcag22*` tags in `a11y_audit.py`. |
| **WCAG 2.1** A/AA | W3C Recommendation | Still cited by **ADA Title II** (state/local government web/mobile). WCAG 2.2 includes all 2.1 A/AA success criteria plus nine new AA criteria—meeting 2.2 AA implies 2.1 AA, but formal Title II claims should cite 2.1 explicitly until the rule is amended. |
| **Section 508** (US federal ICT) | Incorporates WCAG 2.0 Level AA for web content | Federal sites; not the same as Title II or this skill’s default 2.2 tag set. |
| **WCAG 3.0** | Editor’s Draft updated **9 December 2026** | Still not a conformance standard (years from completion). Continue auditing against WCAG 2.2 for legal and procurement claims. See [WCAG 3 Introduction](https://www.w3.org/WAI/standards-guidelines/wcag/wcag3-intro/) and [WCAG 3 Editor’s Draft](https://w3c.github.io/wcag3/guidelines/). |
| **WAI-ARIA 1.3** | Working Draft (June 2026) | Draft roles and states in progress; follow [APG](https://www.w3.org/WAI/ARIA/apg/) and shipped ARIA 1.2 support in browsers for audits. |

## European Union

| Topic | Detail | Source |
| --- | --- | --- |
| **European Accessibility Act (EAA)** | Applies from **28 June 2025** to listed products and services (including e-commerce and consumer banking) traded in the EU. Member states enforce through national authorities. Published sanctions remain rare, but **2026** brought regulator fines in Czechia for missing **accessibility information** (not automated WCAG failures) and high-profile court orders in France—see **EAA enforcement (late 2026)** below. Technical scans still do not satisfy information-statement or notification duties. | [Directive (EU) 2019/882](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32019L0882) |
| **EN 301 549 V4.1.1** | Published **September 2026**; web baseline shifts from WCAG 2.1 to **WCAG 2.2** in clauses 9–11. **Not** cited in the EU Official Journal as of **16 December 2026**—presumption of conformity still follows **V3.2.1** (WCAG 2.1) under the Web Accessibility Directive ([Decision (EU) 2021/1339](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32021D1339)); the Commission’s harmonisation page (last updated **23 November 2026**) still lists only V3.2.1 as harmonised. [AccessibleEU](https://accessible-eu-centre.ec.europa.eu/content-corner/news/european-accessibility-standard-en-301-549-has-been-updated-2026-09-07_en) notes V4.1.1 is not yet the legal reference for EAA/WAD claims. Forecast OJEU citations (**16 December 2026** per [NDA](https://nda.ie/news/en301549-published), **late January 2027** per [Austrian federal accessibility programme](https://www.digitalbarrierefrei.at/de/newsarchiv/detail/harmonisierung-der-neuen-version-von-en301549-verschiebt-sich)) did not materialise by 16 December—treat any date as provisional until EUR-Lex publishes a new implementing decision. | [ETSI EN 301 549 V4.1.1](https://www.etsi.org/deliver/etsi_en/301500_301599/301549/), [WAD standards and harmonisation (EC)](https://digital-strategy.ec.europa.eu/en/policies/web-accessibility-directive-standards-and-harmonisation), [ETSI work item delivery to EC 2026-10-30](https://portal.etsi.org/webapp/workProgram/Report_WorkItem.asp?wki_id=64282) |
| **Practical audit stance** | For EU private-sector EAA work: target **WCAG 2.2 AA** (this skill) and document gaps against the undertaking’s accessibility statement; watch for OJEU citation of V4.1.1 for presumption of conformity. | — |

### EAA enforcement (late 2026)

Use for client context—not pass/fail on a single automated scan:

| Jurisdiction | What happened | Relevance to audits |
| --- | --- | --- |
| **Czechia** | ČOI publishes every administrative fine; multiple **2026** decisions cite **Act 424/2023 § 14(1)** for missing **accessibility information** in terms or equivalent documents ([ČOI guidance](https://coi.gov.cz/pro-podnikatele/pristupnost-vyrobku-a-sluzeb-pro-podnikatele/)). Amounts in open data are modest (e.g. CZK 1,000–25,000 per decision). | Pair technical findings with whether required **information/statement** text exists and is reachable—not only Errors/Contrast counts. |
| **France** | Caen interim order (**4 June 2026**) requires Carrefour France to make **carrefour.fr** and its mobile app accessible within six months, with **€500/day** astreinte from **4 December 2026** if still non-conformant, plus **€10,000** provisional damages ([court decision PDF](https://www.interetaagir.org/wp-content/uploads/2026/06/TJ-de-Caen-ord.-4-juin-2026%5FAPI-DV-et-DROIT-PLURIEL-c.-CARREFOUR.pdf), [Peculiar register](https://peculiar.systems/eaa-sanctions)). As of mid-December 2026 no public source confirms full compliance or astreinte collection—monitor court/association updates. | Shows courts can order full remediation and daily penalties; partial RGAA (~71%) did not satisfy the judge; automated scans should feed remediation evidence, not partial-score arguments. |
| **Netherlands (financial sector)** | AFM reviewed **25** firms’ statements, notifications, and websites (**10 December 2026**); **accessibility problems in all 25** ([AFM news + linked report](https://www.afm.nl/en/sector/actueel/2026/dec/sb-eaa-rapport)). | Sector supervisors are testing real services, not statements alone; expect remediation follow-up. |
| **Netherlands (e-commerce)** | ACM intervention (**March–December 2026**) with ten major webshops after **61%** of ~100 large sites failed a spring 2026 assistive-tech checkout test ([March 2026 announcement](https://www.acm.nl/nl/publicaties/acm-klant-met-beperking-kan-bij-merendeel-grote-webwinkels-niet-terecht)). After ~20 weeks, **98.4%** of identified barriers in the checkout journey were fixed (**15 December 2026**); common issues included missing alts, low contrast, and keyboard/screen-reader blockers ([ACM outcome report](https://www.acm.nl/nl/publicaties/tien-grote-webwinkels-verbeteren-toegankelijkheid)). | Regulators pair experiential testing with remediation deadlines; WAVE-style counts (contrast, alt, labels, empty controls) match ACM’s published failure themes. |

## United States — state and local government (ADA Title II)

| Population | Compliance date (web + mobile apps) | WCAG version |
| --- | --- | --- |
| **50,000+** | **26 April 2027** | 2.1 Level A and AA |
| **Under 50,000** and **special district governments** | **26 April 2028** | 2.1 Level A and AA |

Dates were extended one year by a Department of Justice interim final rule effective **20 April 2026** (previously 24 April 2026 / 26 April 2027). See [ADA.gov fact sheet](https://www.ada.gov/resources/2024-03-08-web-rule/), [Federal Register IFR](https://www.federalregister.gov/documents/2026/04/20/2026-07663/extension-of-compliance-dates-for-nondiscrimination-on-the-basis-of-disability-accessibility-of-web), and [28 CFR § 35.200](https://www.ecfr.gov/current/title-28/chapter-I/part-35/subpart-H).

## Tool versions (reconcile with WAVE)

| Tool | Version (Dec 2026) | Relevance to this skill |
| --- | --- | --- |
| **WAVE** (extension / wave.webaim.org) | **3.3.4.0** (Nov 2026) | Errors align with WCAG 2.2 failures. **Shadow DOM** support improved in 3.3.4; dynamic **retest without full reload** since 3.3.0. **AIM Score** in the extension is WebAIM’s automated formula tied to the Million dataset—not the heuristic `aim_estimate` in our reports. | [Chrome Web Store listing](https://chromewebstore.google.com/detail/wave-evaluation-tool/jbbplnpkjmmeebjpijfedlgcdilocofh) |
| **axe-core** (CDN in `a11y_audit.py`) | **4.14.1** (Nov 2026) | Cross-check pass; **4.14.0** enabled `label-content-name-mismatch` by default (WCAG 2.5.3) and added EN 301 549 v4 tags on rules such as `target-size`. **4.14.1** mostly reduces false positives; it can also add `meta-viewport-scale` violations for invalid `user-scalable` / `maximum-scale`, and change **color-contrast** / **target-size** counts after improved stacking for `position: fixed` and `absolute` elements. | [axe-core 4.14.1 release](https://github.com/dequelabs/axe-core/releases/tag/v4.14.1) |

### Reconciliation gaps vs live WAVE

- **Shadow DOM**: WAVE 3.3.4+ evaluates shadow trees; `a11y_audit.py` scans the light DOM only unless authors expose equivalent nodes—expect fewer findings here than WAVE on Web Components-heavy UIs.
- **AIM Score**: Compare category counts (Errors, Contrast, Alerts), not WAVE’s 0–10 AIM, to this skill’s `aim_estimate`.
- **ARIA headings / `prefers-reduced-motion`**: WAVE 3.3.0.3+ refined these; our scanner uses structural `h1`–`h6` and does not emulate reduced-motion preferences.
- **axe-only rules**: WAVE does not emit axe’s `meta-viewport-scale`; when reconciling, treat those axe violations as extra mobile-zoom policy signal, not a WAVE category mismatch.

## WebAIM Million 2026 (February 2026) — population benchmarks

WAVE API evaluated the top one million home pages (rendered DOM, WCAG 2.2 A/AA detectable failures). Use for **context**, not pass/fail thresholds on a single site:

| Metric | 2026 | 2025 | Trend |
| --- | ---: | ---: | --- |
| Mean **errors per home page** | **56.1** | 51.0 | +10.1% (first increase in several years) |
| Pages with any detected WCAG 2 failure | **95.9%** | 94.8% | Worsened |
| Low-contrast text (pages affected) | **83.9%** | 79.1% | Worsened |
| Missing image `alt` (pages) | 53.1% | 55.5% | Improved slightly |
| Missing form labels (pages) | 51.0% | 48.2% | Worsened |
| Empty links / empty buttons (pages) | 46.3% / 30.6% | — | Still top-six failure types |
| ARIA attributes per page (avg.) | **133+** | — | Pages with more ARIA averaged **more** detected errors (complexity correlation) |

Source: [WebAIM Million 2026](https://webaim.org/projects/million/).

---

*Last reviewed: 2026-12-16. Update when axe-core, WAVE, EN 301 549 citation, EAA enforcement, or Title II dates change.*
