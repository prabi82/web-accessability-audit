#!/usr/bin/env python3
"""
wave-accessibility-audit — WAVE-style segment-by-segment accessibility scanner.

For each URL: injects axe-core AND a custom WAVE-rule DOM scanner into a
Playwright Chromium page, groups every finding by page segment (header, nav,
main, footer, carousel, modal, form, ...), computes WAVE-style category counts
(Errors / Contrast Errors / Alerts / Features / Structure / ARIA), estimates an
AIM-like score, and writes JSON + CSV + a detailed markdown report.

Usage:
  python a11y_audit.py --url https://example.com/
  python a11y_audit.py --config sites.json
  python a11y_audit.py --url https://example.com/ --max-urls 30 --sitemap
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("pip install playwright && playwright install chromium", file=sys.stderr)
    sys.exit(1)

AXE_CDN = "https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.14.1/axe.min.js"

# Weights for AIM-like score estimate (heuristic, documented).
# Confirmed contrast = WAVE "Very low contrast" (solid CSS fallback failed).
# contrast_manual = bg-image present but solid fallback already passes AA.
RULE_WEIGHT = {"error": 3.0, "contrast": 1.5, "contrast_manual": 0.15, "alert": 0.3}

# ---------------------------------------------------------------------------
# In-page scanner: replicates WAVE rule logic in the live DOM.
# Every finding carries: cat (error|contrast|alert|feature|structure|aria),
# rule (WAVE rule id), segment, selector, snippet, hidden, detail.
# ---------------------------------------------------------------------------
DOM_SCANNER_JS = r"""
(stylesMode) => {
  // stylesMode: 'on' (default WAVE view) | 'off' (WAVE "Styles: OFF" — structure/alerts)
  const STYLES_MODE = stylesMode === 'off' ? 'off' : 'on';
  const findings = [];
  const SEGMENT_SELECTOR = [
    'header', 'nav', 'main', 'footer', 'aside', 'form',
    '[role="dialog"]', '.modal', '.offcanvas',
    '.carousel', '.owl-carousel', '.swiper', '.slick-slider',
    'section[id]', 'section[class]'
  ].join(',');

  function segmentOf(el) {
    const seg = el.closest(SEGMENT_SELECTOR);
    if (!seg) return 'body';
    const tag = seg.tagName.toLowerCase();
    if (['header','nav','main','footer','aside','form'].includes(tag)) {
      const id = seg.id ? '#' + seg.id : '';
      return tag + id;
    }
    if (seg.matches('[role="dialog"],.modal,.offcanvas')) return 'modal/offcanvas' + (seg.id ? '#' + seg.id : '');
    if (seg.matches('.carousel,.owl-carousel,.swiper,.slick-slider')) return 'carousel' + (seg.id ? '#' + seg.id : '');
    const label = seg.id ? '#' + seg.id : (seg.className ? '.' + String(seg.className).trim().split(/\s+/)[0] : '');
    return 'section' + label;
  }

  function cssPath(el) {
    if (el.id) return '#' + el.id;
    const parts = [];
    let node = el;
    while (node && node.nodeType === 1 && parts.length < 4) {
      let sel = node.tagName.toLowerCase();
      if (node.className && typeof node.className === 'string') {
        const c = node.className.trim().split(/\s+/)[0];
        if (c) sel += '.' + CSS.escape(c);
      }
      parts.unshift(sel);
      node = node.parentElement;
    }
    return parts.join(' > ');
  }

  function isHidden(el) {
    if (el.closest('[aria-hidden="true"],[hidden]')) return true;
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden') return true;
    const r = el.getBoundingClientRect();
    return r.width === 0 && r.height === 0;
  }

  function accName(el) {
    const aria = (el.getAttribute('aria-label') || '').trim();
    if (aria) return aria;
    const lb = el.getAttribute('aria-labelledby');
    if (lb) {
      const t = lb.split(/\s+/).map(id => {
        const ref = document.getElementById(id);
        return ref ? (ref.innerText || ref.textContent || '').trim() : '';
      }).join(' ').trim();
      if (t) return t;
    }
    const title = (el.getAttribute('title') || '').trim();
    if (title) return title;
    // innerText is empty for display:none subtrees (offcanvas/menus);
    // fall back to textContent so hidden-but-real labels are not "empty".
    const text = (el.innerText || '').trim() || (el.textContent || '').trim();
    if (text) return text;
    const img = el.querySelector('img[alt]');
    if (img && (img.getAttribute('alt') || '').trim()) return img.getAttribute('alt').trim();
    const svgTitle = el.querySelector('svg title');
    if (svgTitle && svgTitle.textContent.trim()) return svgTitle.textContent.trim();
    return '';
  }

  function add(cat, rule, el, detail) {
    findings.push({
      cat, rule,
      segment: segmentOf(el),
      selector: cssPath(el),
      snippet: (el.outerHTML || '').slice(0, 220),
      hidden: isHidden(el),
      styles: STYLES_MODE,
      detail: detail || ''
    });
  }

  // ============ ERRORS ============
  // alt_missing / alt_link_missing / alt_input_missing
  document.querySelectorAll('img').forEach(img => {
    if (img.hasAttribute('alt')) return;
    if (img.getAttribute('role') === 'presentation' || img.getAttribute('role') === 'none') return;
    const inLink = !!img.closest('a[href]');
    add('error', inLink ? 'alt_link_missing' : 'alt_missing', img,
        'src=' + (img.getAttribute('src') || '').slice(-80));
  });
  document.querySelectorAll('input[type="image"]:not([alt])').forEach(el =>
    add('error', 'alt_input_missing', el, ''));
  document.querySelectorAll('area:not([alt])').forEach(el =>
    add('error', 'alt_area_missing', el, ''));

  // label_missing / label_empty / select_missing_label
  document.querySelectorAll('input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=reset]):not([type=image]), textarea, select').forEach(ctrl => {
    const id = ctrl.id;
    let labelled = false, labelEmpty = false;
    if (id) {
      const lab = document.querySelector('label[for="' + CSS.escape(id) + '"]');
      if (lab) { labelled = true; if (!(lab.innerText || '').trim()) labelEmpty = true; }
    }
    if (!labelled && ctrl.closest('label')) labelled = true;
    if (!labelled && ((ctrl.getAttribute('aria-label') || '').trim() || ctrl.getAttribute('aria-labelledby'))) labelled = true;
    if (labelEmpty) add('error', 'label_empty', ctrl, '');
    else if (!labelled) {
      const rule = ctrl.tagName === 'SELECT' ? 'select_missing_label' : 'label_missing';
      const cat = ctrl.tagName === 'SELECT' ? 'alert' : 'error';
      if ((ctrl.getAttribute('title') || '').trim()) add('alert', 'label_title', ctrl, '');
      else add(cat, rule, ctrl, 'name=' + (ctrl.getAttribute('name') || ''));
    }
  });

  // aria_reference_broken
  document.querySelectorAll('[aria-labelledby],[aria-describedby],[aria-controls]').forEach(el => {
    ['aria-labelledby','aria-describedby','aria-controls'].forEach(attr => {
      const v = el.getAttribute(attr);
      if (!v) return;
      v.split(/\s+/).forEach(id => {
        if (id && !document.getElementById(id))
          add('error', 'aria_reference_broken', el, attr + '="' + id + '" target missing');
      });
    });
  });

  // title_invalid / language_missing
  const t = (document.title || '').trim();
  if (!t || /^(untitled|home ?page?|new page)$/i.test(t))
    add('error', 'title_invalid', document.documentElement, 'title="' + t + '"');
  const lang = document.documentElement.getAttribute('lang');
  if (!lang || !/^[a-z]{2}/i.test(lang))
    add('error', 'language_missing', document.documentElement, 'lang="' + (lang || '') + '"');

  // meta_refresh
  document.querySelectorAll('meta[http-equiv="refresh" i]').forEach(el =>
    add('error', 'meta_refresh', el, el.getAttribute('content') || ''));

  // heading_empty
  document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role="heading"]').forEach(h => {
    if (!(h.textContent || '').trim() && !h.querySelector('img[alt]'))
      add('error', 'heading_empty', h, '');
  });

  // button_empty
  document.querySelectorAll('button, [role="button"], input[type=submit], input[type=button], input[type=reset]').forEach(b => {
    if (b.tagName === 'INPUT') {
      if (!(b.value || '').trim()) add('error', 'button_empty', b, '');
      return;
    }
    if (!accName(b)) add('error', 'button_empty', b, '');
  });

  // link_empty
  document.querySelectorAll('a[href]').forEach(a => {
    if (!accName(a)) add('error', 'link_empty', a, 'href=' + (a.getAttribute('href') || '').slice(0, 80));
  });

  // link_skip_broken + broken same-page links
  document.querySelectorAll('a[href^="#"]').forEach(a => {
    const href = a.getAttribute('href');
    if (href === '#' || !href) return;
    const id = href.slice(1);
    if (!document.getElementById(id) && !document.querySelector('a[name="' + CSS.escape(id) + '"]'))
      add('alert', 'link_internal_broken', a, 'href=' + href);
  });

  // th_empty
  document.querySelectorAll('th').forEach(th => {
    if (!(th.textContent || '').trim()) add('error', 'th_empty', th, '');
  });

  // blink / marquee
  document.querySelectorAll('blink').forEach(el => add('error', 'blink', el, ''));
  document.querySelectorAll('marquee').forEach(el => add('error', 'marquee', el, ''));

  // ============ CONTRAST (WAVE-aligned) ============
  // Only with Styles ON — WAVE contrast requires computed colors from CSS.
  // With Styles OFF, skip (matches WAVE: contrast tab needs styles enabled).
  function luminance(r, g, b) {
    const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  }
  function parseColor(s) {
    if (!s) return null;
    s = String(s).trim().toLowerCase();
    if (s === 'transparent') return { r: 0, g: 0, b: 0, a: 0 };
    let m = s.match(/rgba?\(\s*([\d.]+)\s*[, ]\s*([\d.]+)\s*[, ]\s*([\d.]+)(?:\s*[,/]\s*([\d.]+%?))?\s*\)/);
    if (m) {
      let a = m[4] === undefined ? 1 : parseFloat(m[4]);
      if (m[4] && String(m[4]).endsWith('%')) a = a / 100;
      return { r: +m[1], g: +m[2], b: +m[3], a: a };
    }
    m = s.match(/^#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i);
    if (m) {
      let h = m[1];
      if (h.length === 3) h = h.split('').map(c => c + c).join('');
      const a = h.length === 8 ? parseInt(h.slice(6, 8), 16) / 255 : 1;
      return { r: parseInt(h.slice(0, 2), 16), g: parseInt(h.slice(2, 4), 16),
               b: parseInt(h.slice(4, 6), 16), a };
    }
    return null;
  }
  function toHex(c) {
    const h = n => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, '0');
    return '#' + h(c.r) + h(c.g) + h(c.b);
  }
  function alphaBlend(fg, bg) {
    // fg over bg (both 0–255 / alpha 0–1)
    const a = fg.a + bg.a * (1 - fg.a);
    if (a <= 0) return { r: 0, g: 0, b: 0, a: 0 };
    return {
      r: (fg.r * fg.a + bg.r * bg.a * (1 - fg.a)) / a,
      g: (fg.g * fg.a + bg.g * bg.a * (1 - fg.a)) / a,
      b: (fg.b * fg.a + bg.b * bg.a * (1 - fg.a)) / a,
      a
    };
  }
  function hasBgImage(st) {
    const bi = st.backgroundImage || 'none';
    return bi !== 'none' && bi !== '';
  }
  function effectiveBg(el) {
    // Resolve solid fallback color the way WAVE does:
    // walk ancestors, alpha-blend translucent backgrounds, ignore image pixels
    // but remember that an image/gradient was present (for reporting).
    let hasImage = false;
    let layered = { r: 0, g: 0, b: 0, a: 0 };
    let node = el;
    while (node && node.nodeType === 1) {
      const st = getComputedStyle(node);
      if (hasBgImage(st)) hasImage = true;
      const c = parseColor(st.backgroundColor || '');
      if (c && c.a > 0.01) {
        // paint this layer underneath what we've already collected from descendants
        layered = layered.a <= 0 ? { ...c } : alphaBlend(layered, c);
        if (layered.a >= 0.99) {
          return { color: { r: layered.r, g: layered.g, b: layered.b, a: 1 }, hasImage };
        }
      }
      node = node.parentElement;
    }
    const page = { r: 255, g: 255, b: 255, a: 1 };
    const final = layered.a > 0.01 ? alphaBlend(layered, page) : page;
    return { color: { r: final.r, g: final.g, b: final.b, a: 1 }, hasImage };
  }
  function contrastRatio(fg, bg) {
    const L1 = luminance(fg.r, fg.g, fg.b), L2 = luminance(bg.r, bg.g, bg.b);
    return (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
  }
  function checkContrastOn(el, fg, opts) {
    opts = opts || {};
    if (!fg || fg.a < 0.15) return; // fully transparent text — skip
    const st = getComputedStyle(el);
    const fontPx = opts.fontPx != null ? opts.fontPx : (parseFloat(st.fontSize) || 16);
    const bold = opts.bold != null ? opts.bold : (parseInt(st.fontWeight, 10) >= 700);
    const large = fontPx >= 24 || (fontPx >= 18.66 && bold);
    const need = large ? 3.0 : 4.5;
    const bgInfo = effectiveBg(el);
    // For replaced/form controls, prefer the element's own opaque background
    // when present (WAVE flags button fills this way).
    if (opts.useOwnBg) {
      const own = parseColor(st.backgroundColor || '');
      if (own && own.a >= 0.99) bgInfo.color = own;
      else if (own && own.a > 0.01) {
        const under = effectiveBg(el.parentElement || el);
        bgInfo.color = alphaBlend(own, under.color);
        bgInfo.hasImage = bgInfo.hasImage || under.hasImage;
      }
      if (hasBgImage(st)) bgInfo.hasImage = true;
    }
    const ratio = contrastRatio(fg, bgInfo.color);
    const sizeNote = fontPx.toFixed(0) + 'px' + (bold ? ' bold' : '');
    const hex = 'fg=' + toHex(fg) + ' bg=' + toHex(bgInfo.color);
    if (ratio < need) {
      let detail = 'ratio ' + ratio.toFixed(2) + ':1 (need ' + need + ':1) ' + hex + ' ' + sizeNote;
      if (bgInfo.hasImage) {
        detail += ' [solid CSS fallback fails with background-image/gradient present — WAVE counts this]';
      }
      add('contrast', 'contrast', el, detail);
    } else if (bgInfo.hasImage && !opts.skipManual) {
      // Solid fallback passes AA, but real pixels are a photo/gradient —
      // keep a lighter manual flag so agents still verify the rendered look.
      add('contrast', 'contrast_manual', el,
          'text over background-image/gradient; solid fallback OK (' +
          ratio.toFixed(2) + ':1) — verify rendered contrast (need ' + need + ':1) ' + hex);
    }
  }
  const seenContrast = new Set();
  if (STYLES_MODE === 'on') {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
      acceptNode: n => (n.textContent || '').trim().length > 1
        ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT
    });
    let tn;
    while ((tn = walker.nextNode())) {
      const el = tn.parentElement;
      if (!el || seenContrast.has(el)) continue;
      seenContrast.add(el);
      if (['SCRIPT','STYLE','NOSCRIPT','TEMPLATE'].includes(el.tagName)) continue;
      if (isHidden(el)) continue;
      const st = getComputedStyle(el);
      if (parseFloat(st.opacity || '1') < 0.15) continue;
      const fg = parseColor(st.color || '');
      if (!fg) continue;
      const bgInfo = effectiveBg(el);
      const fgEff = fg.a < 0.99 ? alphaBlend(fg, bgInfo.color) : fg;
      checkContrastOn(el, fgEff, {});
    }
    document.querySelectorAll(
      'button, input[type=submit], input[type=button], input[type=reset], [role="button"]'
    ).forEach(el => {
      if (seenContrast.has(el) || isHidden(el)) return;
      seenContrast.add(el);
      const st = getComputedStyle(el);
      const fg = parseColor(st.color || '');
      if (!fg) return;
      checkContrastOn(el, fg, { useOwnBg: true, skipManual: true });
    });
  }

  // ============ ALERTS (WAVE yellow warnings) ============
  // Core WAVE alert set seen on CAA + common portal patterns:
  // alt_suspicious, fieldset_missing, heading_skipped, link_redundant,
  // link_pdf (+ office docs), accesskey, link_suspicious, tabindex, …

  // --- alt_suspicious / alt_redundant / alt_long ---
  const SUSPICIOUS_ALT = /^(arrow|icon|bullet|button|image|photo|picture|graphic|logo|img|spacer|banner|decoration|decorative|separator|line|bg|background|\*|_|\.|\-\-)$/i;
  document.querySelectorAll('img[alt]').forEach(img => {
    const alt = (img.getAttribute('alt') || '').trim();
    if (!alt) return; // empty alt is a Feature (decorative), not this alert
    if (/\.(jpe?g|png|gif|webp|svg)$/i.test(alt) || SUSPICIOUS_ALT.test(alt))
      add('alert', 'alt_suspicious', img, 'alt="' + alt.slice(0, 60) + '"');
    else if (/^(image of|photo of|picture of|graphic of)/i.test(alt))
      add('alert', 'alt_redundant', img, 'alt="' + alt.slice(0, 60) + '"');
    else if (alt.length > 125)
      add('alert', 'alt_long', img, alt.length + ' chars');
  });

  // --- fieldset_missing: radio (and checkbox) groups without fieldset ---
  const radioGroups = new Map();
  document.querySelectorAll('input[type="radio"][name]').forEach(r => {
    const n = r.getAttribute('name');
    if (!radioGroups.has(n)) radioGroups.set(n, []);
    radioGroups.get(n).push(r);
  });
  radioGroups.forEach((group, name) => {
    if (group.length < 2) return;
    const allInFieldset = group.every(r => r.closest('fieldset'));
    if (!allInFieldset) {
      const first = group[0];
      const label = first.id
        ? document.querySelector('label[for="' + CSS.escape(first.id) + '"]')
        : first.closest('label');
      add('alert', 'fieldset_missing', label || first,
          'radio group name="' + name + '" (' + group.length + ' options) needs fieldset/legend');
    }
  });
  // Checkbox clusters that share a name (less common) 
  const checkGroups = new Map();
  document.querySelectorAll('input[type="checkbox"][name]').forEach(c => {
    const n = c.getAttribute('name');
    if (!n) return;
    if (!checkGroups.has(n)) checkGroups.set(n, []);
    checkGroups.get(n).push(c);
  });
  checkGroups.forEach((group, name) => {
    if (group.length < 2) return;
    if (group.every(c => c.closest('fieldset'))) return;
    add('alert', 'fieldset_missing', group[0],
        'checkbox group name="' + name + '" (' + group.length + ' options) needs fieldset/legend');
  });

  // --- heading_skipped / h1_missing / heading_missing ---
  // Include hidden headings (WAVE Styles OFF reveals them; menus/offcanvas matter)
  const hs = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')];
  if (hs.length === 0) add('alert', 'heading_missing', document.body, '');
  else {
    if (!document.querySelector('h1')) add('alert', 'h1_missing', document.body, '');
    let prev = 0;
    hs.forEach(h => {
      const lvl = +h.tagName[1];
      if (prev && lvl > prev + 1)
        add('alert', 'heading_skipped', h, 'h' + prev + ' -> h' + lvl);
      prev = lvl;
    });
  }

  // region_missing
  if (!document.querySelector('main,[role="main"],header,[role="banner"],nav,[role="navigation"],footer,[role="contentinfo"]'))
    add('alert', 'region_missing', document.body, '');

  // --- link_pdf / office docs / link_suspicious ---
  document.querySelectorAll('a[href]').forEach(a => {
    const txt = accName(a).toLowerCase();
    const href = a.getAttribute('href') || '';
    if (/^(click here|here|more|read more|learn more|details|link|continue)\.?$/i.test(txt))
      add('alert', 'link_suspicious', a, 'text="' + txt + '"');
    if (/\.pdf(\?|#|$)/i.test(href)) add('alert', 'link_pdf', a, href.slice(-80));
    else if (/\.docx?(\?|#|$)/i.test(href)) add('alert', 'link_word', a, href.slice(-80));
    else if (/\.xlsx?(\?|#|$)/i.test(href)) add('alert', 'link_excel', a, href.slice(-80));
    else if (/\.pptx?(\?|#|$)/i.test(href)) add('alert', 'link_powerpoint', a, href.slice(-80));
  });

  // --- link_redundant (WAVE): multiple links to same URL in one card/slide ---
  const redundantSeen = new Set();
  function flagRedundant(a, why) {
    if (redundantSeen.has(a)) return;
    redundantSeen.add(a);
    add('alert', 'link_redundant', a, why);
  }
  document.querySelectorAll('a[href]').forEach(a => {
    const next = a.nextElementSibling;
    if (next && next.tagName === 'A' && next.getAttribute('href') === a.getAttribute('href')
        && (a.getAttribute('href') || '') !== '#')
      flagRedundant(next, 'adjacent duplicate link');
  });
  document.querySelectorAll(
    '.carousel-item, .owl-item, .news_card, .service_card, .flip-card, article, .card, li, figure'
  ).forEach(box => {
    const byHref = new Map();
    box.querySelectorAll('a[href]').forEach(a => {
      let href = a.getAttribute('href') || '';
      if (!href || href === '#' || href.startsWith('javascript:')) return;
      try { href = new URL(href, location.href).href; } catch (e) {}
      if (!byHref.has(href)) byHref.set(href, []);
      byHref.get(href).push(a);
    });
    byHref.forEach((links, href) => {
      if (links.length < 2) return;
      for (let i = 1; i < links.length; i++)
        flagRedundant(links[i], 'same href as another link in container (' + String(href).slice(-70) + ')');
    });
  });

  // --- accesskey (WAVE always alerts) ---
  document.querySelectorAll('[accesskey]').forEach(el => {
    add('alert', 'accesskey', el,
        'accesskey="' + el.getAttribute('accesskey') + '" — may conflict with AT/browser shortcuts');
  });

  // tabindex > 0
  document.querySelectorAll('[tabindex]').forEach(el => {
    const v = parseInt(el.getAttribute('tabindex'), 10);
    if (v > 0) add('alert', 'tabindex', el, 'tabindex=' + v);
  });

  // very small / justified text (styles on only — needs computed style)
  if (STYLES_MODE === 'on') {
    seenContrast.forEach(el => {
      const st = getComputedStyle(el);
      const px = parseFloat(st.fontSize) || 16;
      if (px < 10 && (el.innerText || '').trim().length > 3)
        add('alert', 'text_small', el, px.toFixed(1) + 'px');
      if (st.textAlign === 'justify')
        add('alert', 'text_justified', el, '');
    });
  }

  // device-dependent handlers
  document.querySelectorAll('[onmouseover]:not([onfocus]),[ondblclick]').forEach(el =>
    add('alert', 'event_handler', el, ''));

  // noscript
  document.querySelectorAll('noscript').forEach(el => add('alert', 'noscript', el, ''));

  // ============ FEATURES (counts) ============
  const features = {
    alt: document.querySelectorAll('img[alt]:not([alt=""])').length,
    alt_null: document.querySelectorAll('img[alt=""]').length,
    label: document.querySelectorAll('label[for]').length,
    fieldset: document.querySelectorAll('fieldset').length,
    figure: document.querySelectorAll('figure').length,
    lang: lang ? 1 : 0,
    link_skip: document.querySelectorAll('a[href^="#"][class*="skip" i], a[href="#main"], a[href="#content"]').length
  };

  // ============ STRUCTURE (counts) ============
  const structure = {
    h1: document.querySelectorAll('h1').length,
    h2: document.querySelectorAll('h2').length,
    h3: document.querySelectorAll('h3').length,
    h4: document.querySelectorAll('h4').length,
    h5: document.querySelectorAll('h5').length,
    h6: document.querySelectorAll('h6').length,
    ul: document.querySelectorAll('ul').length,
    ol: document.querySelectorAll('ol').length,
    dl: document.querySelectorAll('dl').length,
    header: document.querySelectorAll('header,[role="banner"]').length,
    nav: document.querySelectorAll('nav,[role="navigation"]').length,
    main: document.querySelectorAll('main,[role="main"]').length,
    aside: document.querySelectorAll('aside,[role="complementary"]').length,
    footer: document.querySelectorAll('footer,[role="contentinfo"]').length,
    search: document.querySelectorAll('[role="search"],search').length,
    table_data: document.querySelectorAll('table').length,
    th: document.querySelectorAll('th').length,
    iframe: document.querySelectorAll('iframe').length
  };

  // ============ ARIA (counts) ============
  const aria = {
    aria_label: document.querySelectorAll('[aria-label]').length,
    aria_labelledby: document.querySelectorAll('[aria-labelledby]').length,
    aria_describedby: document.querySelectorAll('[aria-describedby]').length,
    aria_live: document.querySelectorAll('[aria-live],[role="alert"],[role="status"]').length,
    aria_expanded: document.querySelectorAll('[aria-expanded]').length,
    aria_haspopup: document.querySelectorAll('[aria-haspopup]').length,
    aria_hidden: document.querySelectorAll('[aria-hidden="true"]').length,
    role_button: document.querySelectorAll('[role="button"]').length,
    role_menu: document.querySelectorAll('[role="menu"],[role="menubar"],[role="menuitem"]').length,
    tabindex_any: document.querySelectorAll('[tabindex]').length,
    total_aria_attrs: document.querySelectorAll(
      '[aria-label],[aria-labelledby],[aria-describedby],[aria-hidden],[aria-expanded],[aria-haspopup],[aria-live],[aria-controls],[aria-current],[aria-selected],[role]'
    ).length
  };

  // element count for density scoring
  const elementCount = document.querySelectorAll('*').length;

  return { findings, features, structure, aria, elementCount,
           title: document.title, lang: lang || '' };
}
"""


def fetch_sitemap(url: str, limit: int) -> list[str]:
    host = urlparse(url).netloc
    sm_url = f"https://{host}/sitemap.xml"
    try:
        req = urllib.request.Request(sm_url, headers={"User-Agent": "Mozilla/5.0 A11yAudit"})
        raw = urllib.request.urlopen(req, timeout=30).read()
        root = ET.fromstring(raw)
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [x.text.strip() for x in root.findall(".//sm:loc", ns) if x.text]
        pages = [u for u in locs if not u.endswith(".xml") and urlparse(u).netloc.endswith(host.replace("www.", ""))]
        return list(dict.fromkeys(pages))[:limit]
    except Exception as e:
        print(f"WARN sitemap: {e}", file=sys.stderr)
        return []


DISABLE_STYLES_JS = r"""
() => {
  // WAVE "Styles: OFF" — disable author stylesheets so structure/alerts
  // (and CSS-hidden content) can be inspected without layout chrome.
  for (const sheet of Array.from(document.styleSheets)) {
    try { sheet.disabled = true; } catch (e) {}
  }
  document.querySelectorAll('link[rel="stylesheet"], link[rel="preload"][as="style"], style').forEach(el => {
    try { el.disabled = true; } catch (e) {}
    if (el.tagName === 'STYLE') {
      el.setAttribute('data-a11y-style-backup', el.textContent || '');
      el.textContent = '';
    }
  });
  return true;
}
"""


def merge_dom_scans(dom_on: dict, dom_off: dict | None) -> dict:
    """Keep Styles ON as primary (contrast + baseline). Add unique Styles OFF findings."""
    if not dom_off:
        return dom_on
    merged = dict(dom_on)
    findings = list(dom_on.get("findings") or [])
    seen = {(f.get("cat"), f.get("rule"), f.get("selector"), (f.get("detail") or "")[:100])
            for f in findings}
    extra = 0
    for f in dom_off.get("findings") or []:
        if f.get("cat") == "contrast":
            continue  # contrast meaningless / skipped with styles off
        key = (f.get("cat"), f.get("rule"), f.get("selector"), (f.get("detail") or "")[:100])
        if key in seen:
            continue
        row = dict(f)
        det = row.get("detail") or ""
        if "[styles=off]" not in det:
            row["detail"] = (det + " [styles=off]").strip()
        row["styles"] = "off"
        findings.append(row)
        seen.add(key)
        extra += 1
    merged["findings"] = findings
    merged["styles_off_extra_findings"] = extra
    return merged


async def scan_page(page, url: str, styles_off_pass: bool = True) -> dict:
    resp = await page.goto(url, wait_until="networkidle", timeout=90000)
    status = resp.status if resp else 0
    await page.add_script_tag(url=AXE_CDN)
    axe = await page.evaluate(
        """async () => {
            const r = await axe.run(document, {
                runOnly: { type: 'tag',
                    values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice'] },
                resultTypes: ['violations','incomplete']
            });
            const slim = arr => arr.map(v => ({
                id: v.id, impact: v.impact, help: v.help,
                tags: v.tags.filter(t => /^wcag\\d|^best/.test(t)),
                nodes: v.nodes.slice(0, 50).map(n => ({
                    target: (n.target || [''])[0],
                    html: (n.html || '').slice(0, 200),
                    summary: (n.failureSummary || '').slice(0, 300)
                }))
            }));
            return { violations: slim(r.violations), incomplete: slim(r.incomplete) };
        }"""
    )
    # Pass 1: Styles ON (WAVE default) — errors, contrast, alerts
    dom_on = await page.evaluate(DOM_SCANNER_JS, "on")
    dom_off = None
    if styles_off_pass:
        # Pass 2: Styles OFF — WAVE sidebar tip "disable styles to view elements"
        await page.evaluate(DISABLE_STYLES_JS)
        await page.wait_for_timeout(150)
        dom_off = await page.evaluate(DOM_SCANNER_JS, "off")
    dom = merge_dom_scans(dom_on, dom_off)
    return {
        "url": url,
        "final_url": page.url,
        "status": status,
        "axe": axe,
        "dom": dom,
        "styles_off_pass": bool(styles_off_pass),
    }


def score_page(dom: dict) -> dict:
    errors = contrast = manual = alerts = 0
    for f in dom["findings"]:
        if f["cat"] == "error":
            errors += 1
        elif f["cat"] == "contrast":
            if f["rule"] == "contrast_manual":
                manual += 1
            else:
                contrast += 1
        elif f["cat"] == "alert":
            alerts += 1
    elements = max(dom.get("elementCount", 1), 1)
    # AIM-like estimate (heuristic — not WebAIM's formula):
    # weighted issues per 100 elements, mapped through a saturating curve so
    # score = 10 for a clean page and approaches 0.5 for very dense failures.
    penalty = (errors * RULE_WEIGHT["error"]
               + contrast * RULE_WEIGHT["contrast"]
               + manual * RULE_WEIGHT["contrast_manual"]
               + alerts * RULE_WEIGHT["alert"])
    density = penalty / (elements / 100)
    score = round(10 - 9.5 * density / (density + 6), 1)
    return {"errors": errors, "contrast_errors": contrast,
            "contrast_manual": manual, "alerts": alerts,
            "features": sum(dom.get("features", {}).values()),
            "structure": sum(dom.get("structure", {}).values()),
            "aria": dom.get("aria", {}).get("total_aria_attrs", 0),
            "elements": elements, "aim_estimate": score}


def write_report(out_dir: Path, run_id: str, results: list[dict]) -> Path:
    report = out_dir / "A11Y-AUDIT-REPORT.md"
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# Accessibility Audit Report ({run_id})",
        "",
        f"**Date:** {now}  ",
        f"**Pages scanned:** {len(results)}  ",
        "**Method:** WAVE-style rule engine + axe-core 4.14 (WCAG 2.2 A/AA), segment-grouped",
        "",
        "> AIM estimate is a heuristic density score (10 = clean), not WebAIM's official metric.",
        "",
        "## Site summary",
        "",
        "| Page | Errors | Contrast | Contrast (manual) | Alerts | Features | Structure | ARIA | AIM est. |",
        "|------|-------:|---------:|------------------:|-------:|---------:|----------:|-----:|---------:|",
    ]
    for r in results:
        s = r["score"]
        path = urlparse(r["url"]).path or "/"
        lines.append(
            f"| `{path}` | {s['errors']} | {s['contrast_errors']} | {s['contrast_manual']} | {s['alerts']} "
            f"| {s['features']} | {s['structure']} | {s['aria']} | {s['aim_estimate']} |"
        )

    # site-wide rule rollup
    rule_counter: Counter = Counter()
    for r in results:
        for f in r["dom"]["findings"]:
            if f["cat"] in ("error", "contrast", "alert"):
                rule_counter[(f["cat"], f["rule"])] += 1
    lines += ["", "## Most frequent issues (site-wide)", "",
              "| Category | WAVE rule | Instances |", "|----------|-----------|----------:|"]
    for (cat, rule), n in rule_counter.most_common(25):
        lines.append(f"| {cat} | `{rule}` | {n} |")

    # Alert (warning) breakdown — matches WAVE yellow icons
    alert_counter: Counter = Counter()
    for r in results:
        for f in r["dom"]["findings"]:
            if f["cat"] == "alert":
                alert_counter[f["rule"]] += 1
    if alert_counter:
        lines += ["", "## Alerts / warnings breakdown (WAVE yellow)", "",
                  "| WAVE alert | Instances | What it means |",
                  "|------------|----------:|---------------|",]
        alert_help = {
            "alt_suspicious": "Vague/useless alt (e.g. arrow, icon, filename)",
            "fieldset_missing": "Radio/checkbox group without fieldset/legend",
            "heading_skipped": "Heading level jumps (e.g. h1→h5)",
            "link_redundant": "Multiple links to the same URL in one card/slide",
            "link_pdf": "Link points to a PDF — label should say PDF",
            "link_word": "Link points to a Word document",
            "link_excel": "Link points to an Excel document",
            "link_powerpoint": "Link points to a PowerPoint document",
            "accesskey": "accesskey may conflict with AT/browser shortcuts",
            "link_suspicious": "Ambiguous link text (click here / read more)",
            "tabindex": "Positive tabindex disrupts focus order",
            "h1_missing": "Page has no h1",
            "heading_missing": "Page has no headings",
            "text_small": "Text smaller than 10px",
            "text_justified": "Justified text can be hard to read",
            "event_handler": "Mouse-only event handler",
            "noscript": "noscript content present",
            "region_missing": "No landmark regions",
            "link_internal_broken": "Same-page # link target missing",
            "alt_redundant": "Alt starts with “image of…”",
            "alt_long": "Alt text longer than 125 characters",
        }
        for rule, n in alert_counter.most_common():
            lines.append(f"| `{rule}` | {n} | {alert_help.get(rule, 'See WAVE catalog')} |")
        lines += ["",
                  "> Tip: WAVE’s **Styles: OFF** toggle disables CSS so you can see "
                  "icons/structure for these alerts. This audit runs a Styles OFF pass "
                  "by default; extras are tagged `[styles=off]` in detail.",
                  ""]

    # per-page detail grouped by segment
    for r in results:
        s = r["score"]
        lines += ["", "---", "",
                  f"## {r['url']}",
                  "",
                  f"Status {r['status']} — title: \"{r['dom'].get('title','')[:90]}\" — lang: `{r['dom'].get('lang','?')}`",
                  "",
                  f"**Errors {s['errors']} | Contrast {s['contrast_errors']} | Alerts {s['alerts']} | AIM est. {s['aim_estimate']}**",
                  ""]
        by_seg: dict[str, list] = defaultdict(list)
        for f in r["dom"]["findings"]:
            if f["cat"] in ("error", "contrast", "alert"):
                by_seg[f["segment"]].append(f)
        for seg in sorted(by_seg, key=lambda k: -sum(1 for x in by_seg[k] if x["cat"] == "error")):
            items = by_seg[seg]
            e = sum(1 for x in items if x["cat"] == "error")
            c = sum(1 for x in items if x["cat"] == "contrast")
            a = sum(1 for x in items if x["cat"] == "alert")
            lines.append(f"### Segment: `{seg}` — {e} errors, {c} contrast, {a} alerts")
            lines.append("")
            # Dedupe identical (rule, selector) rows — carousels clone slides,
            # so the same template defect appears many times.
            grouped: dict[tuple, dict] = {}
            for f in items:
                key = (f["cat"], f["rule"], f["selector"])
                if key in grouped:
                    grouped[key]["n"] += 1
                else:
                    grouped[key] = {"f": f, "n": 1}
            ordered = sorted(grouped.values(), key=lambda g: (
                "error contrast alert".split().index(g["f"]["cat"]), g["f"]["rule"]))
            for g in ordered[:40]:
                f = g["f"]
                hid = " *(hidden)*" if f["hidden"] else ""
                soff = " *(styles off)*" if f.get("styles") == "off" or "[styles=off]" in (f.get("detail") or "") else ""
                det = f" — {f['detail']}" if f["detail"] else ""
                mult = f" ×{g['n']}" if g["n"] > 1 else ""
                lines.append(f"- **[{f['cat']}] `{f['rule']}`**{mult}{hid}{soff} `{f['selector']}`{det}")
            if len(ordered) > 40:
                lines.append(f"- ... {len(ordered) - 40} more unique (see JSON)")
            lines.append("")
        # axe cross-check
        ax_v = r["axe"]["violations"]
        if ax_v:
            lines.append("### axe-core cross-check")
            lines.append("")
            for v in ax_v[:15]:
                lines.append(f"- `{v['id']}` ({v['impact']}) x{len(v['nodes'])} — {v['help']}")
            lines.append("")

    lines += ["", "## Remediation priority", "",
              "1. **Errors** — fix all; each is a WCAG failure blocking assistive-technology users.",
              "2. **Contrast** — fix confirmed ratios (solid CSS fallback); verify `contrast_manual`.",
              "3. **Alerts (warnings)** — triage: fieldset/headings/alt/PDF labels/redundant links first; "
              "accesskey is often leave-or-document.",
              "4. Re-run this audit after fixes and compare Errors + Contrast + Alerts counts.",
              ""]
    report.write_text("\n".join(lines), encoding="utf-8")
    return report


async def run(urls: list[str], out_dir: Path, run_id: str, viewport: dict,
              styles_off_pass: bool = True) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(viewport=viewport,
                                        user_agent="Mozilla/5.0 A11yAudit/1.0",
                                        ignore_https_errors=True)
        page = await ctx.new_page()
        for i, url in enumerate(urls, 1):
            print(f"[{i}/{len(urls)}] {url}", flush=True)
            try:
                r = await scan_page(page, url, styles_off_pass=styles_off_pass)
                r["score"] = score_page(r["dom"])
                results.append(r)
                s = r["score"]
                extra = r["dom"].get("styles_off_extra_findings", 0)
                print(f"    errors={s['errors']} contrast={s['contrast_errors']} "
                      f"alerts={s['alerts']} aim~{s['aim_estimate']}"
                      + (f" (+{extra} styles-off)" if extra else ""),
                      flush=True)
            except Exception as e:
                print(f"    FAILED: {e}", file=sys.stderr, flush=True)
        await browser.close()

    (out_dir / "results.json").write_text(
        json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")

    with (out_dir / "findings.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["url", "category", "rule", "segment", "selector", "hidden", "styles", "detail"])
        for r in results:
            for f in r["dom"]["findings"]:
                if f["cat"] in ("error", "contrast", "alert"):
                    w.writerow([r["url"], f["cat"], f["rule"], f["segment"],
                                f["selector"], f["hidden"], f.get("styles", "on"),
                                f["detail"][:200]])

    report = write_report(out_dir, run_id, results)
    print(f"\nReport: {report}", flush=True)
    print(f"CSV:    {out_dir / 'findings.csv'}", flush=True)
    print(f"JSON:   {out_dir / 'results.json'}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="WAVE-style accessibility audit")
    ap.add_argument("--url", action="append", help="Page URL (repeatable)")
    ap.add_argument("--config", type=Path, help="JSON config: {urls:[], output_dir, run_id}")
    ap.add_argument("--sitemap", action="store_true", help="Expand first --url host via sitemap.xml")
    ap.add_argument("--max-urls", type=int, default=25)
    ap.add_argument("--output", type=Path, default=Path("./a11y-audit-out"))
    ap.add_argument("--mobile", action="store_true", help="390x844 viewport instead of 1366x900")
    ap.add_argument(
        "--no-styles-off",
        action="store_true",
        help="Skip WAVE Styles OFF pass (default: run Styles ON + Styles OFF)",
    )
    args = ap.parse_args()

    urls: list[str] = []
    out_dir = args.output
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    if args.config:
        cfg = json.loads(args.config.read_text(encoding="utf-8"))
        urls = cfg.get("urls", [])
        out_dir = Path(cfg.get("output_dir", out_dir))
        run_id = cfg.get("run_id", run_id)
    if args.url:
        urls.extend(args.url)
    if args.sitemap and urls:
        urls.extend(u for u in fetch_sitemap(urls[0], args.max_urls) if u not in urls)
    urls = urls[: args.max_urls]
    if not urls:
        ap.error("Provide --url or --config with urls")

    viewport = {"width": 390, "height": 844} if args.mobile else {"width": 1366, "height": 900}
    out = out_dir / f"A11Y-AUDIT-{run_id}"
    t0 = time.time()
    asyncio.run(run(urls, out, run_id, viewport, styles_off_pass=not args.no_styles_off))
    print(f"Done in {time.time() - t0:.0f}s -> {out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
