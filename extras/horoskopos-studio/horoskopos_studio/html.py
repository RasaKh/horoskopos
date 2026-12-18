# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Self-contained interactive HTML workspace renderer for horoskopos-studio."""

from __future__ import annotations

import html as _html
import json
from typing import Any

from horoskopos import Subject

from .data import chart_payload
from .themes import (
    ASPECT_GLYPHS,
    LOT_GLYPHS,
    PLANET_GLYPHS,
    SIGN_ABBR,
    SIGN_ELEMENTS,
    SIGN_GLYPHS,
    SIGNS,
    THEMES,
    VEDIC_ABBR,
)

_PRESET_CITIES: list[dict[str, Any]] = [
    {"name": "Istanbul", "lat": 41.0082, "lon": 28.9784, "tz": "Europe/Istanbul"},
    {"name": "London", "lat": 51.5074, "lon": -0.1278, "tz": "Europe/London"},
    {"name": "New York", "lat": 40.7128, "lon": -74.0060, "tz": "America/New_York"},
    {"name": "Tokyo", "lat": 35.6762, "lon": 139.6503, "tz": "Asia/Tokyo"},
    {"name": "Mumbai", "lat": 19.0760, "lon": 72.8777, "tz": "Asia/Kolkata"},
    {"name": "Tromsø Polar", "lat": 69.6492, "lon": 18.9553, "tz": "Europe/Oslo"},
]


def _safe_json_embed(data: Any) -> str:
    return (
        json.dumps(data, ensure_ascii=False, allow_nan=False)
        .replace("</", "<\\/")
        .replace("<!--", "<\\!--")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _theme_css_vars(theme_dict: dict[str, Any]) -> str:
    elems = theme_dict["elements"]
    asps = theme_dict["aspects"]
    pairs = [
        ("--canvas", theme_dict["canvas"]),
        ("--panel", theme_dict["panel"]),
        ("--elevated", theme_dict["elevated"]),
        ("--border", theme_dict["border"]),
        ("--hairline", theme_dict["hairline"]),
        ("--gold-hairline", theme_dict["gold_hairline"]),
        ("--accent", theme_dict["accent"]),
        ("--ink", theme_dict["ink"]),
        ("--muted", theme_dict["muted"]),
        ("--transit", theme_dict["transit"]),
        ("--fire", elems["fire"]),
        ("--earth", elems["earth"]),
        ("--air", elems["air"]),
        ("--water", elems["water"]),
        ("--asp-conjunction", asps["conjunction"]),
        ("--asp-trine", asps["trine"]),
        ("--asp-sextile", asps["sextile"]),
        ("--asp-square", asps["square"]),
        ("--asp-opposition", asps["opposition"]),
        ("--wheel-bg", theme_dict["wheel_bg"]),
        ("--wheel-ring", theme_dict["wheel_ring"]),
        ("--degree-tick", theme_dict["degree_tick"]),
        ("--cusp-line", theme_dict["cusp_line"]),
        ("--angle-line", theme_dict["angle_line"]),
        ("--retrograde", theme_dict["retrograde"]),
    ]
    return "\n".join(f"  {k}: {v};" for k, v in pairs)


def _build_css() -> str:
    astro_vars = _theme_css_vars(THEMES["astrolabe"])
    manu_vars = _theme_css_vars(THEMES["manuscript"])
    return f"""
:root[data-theme="astrolabe"] {{
{astro_vars}
  --font-display: Georgia, "Times New Roman", serif;
  --font-sans: "DejaVu Sans", "Noto Sans", "Segoe UI", system-ui, -apple-system, sans-serif;
  --font-mono: ui-monospace, "Cascadia Mono", "SFMono-Regular", Menlo, monospace;
}}
:root[data-theme="manuscript"] {{
{manu_vars}
  --font-display: Georgia, "Times New Roman", serif;
  --font-sans: "DejaVu Sans", "Noto Sans", "Segoe UI", system-ui, -apple-system, sans-serif;
  --font-mono: ui-monospace, "Cascadia Mono", "SFMono-Regular", Menlo, monospace;
}}
* {{ box-sizing: border-box; }}
html, body {{
  margin: 0;
  padding: 0;
  background: var(--canvas);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 13px;
  line-height: 1.45;
  transition: background-color 180ms ease, color 180ms ease;
}}
button, input, select {{
  font: inherit;
  color: inherit;
}}
.studio-shell {{
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}}
.studio-bar {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px 14px;
  padding: 9px 16px;
  background: var(--panel);
  border-bottom: 1px solid var(--border);
  position: sticky;
  top: 0;
  z-index: 30;
  transition: background-color 180ms ease, border-color 180ms ease;
}}
.brand-wrap {{
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}}
.brand-title {{
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--ink);
  white-space: nowrap;
}}
.summary-pill {{
  display: inline-flex;
  align-items: center;
  padding-left: 10px;
  border-left: 1px solid var(--border);
  color: var(--muted);
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 520px;
}}
.bar-controls {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}}
.segmented {{
  display: inline-flex;
  background: var(--elevated);
  border: 1px solid var(--border);
  border-radius: 3px;
  padding: 2px;
  gap: 2px;
}}
.segmented button {{
  border: none;
  background: transparent;
  color: var(--muted);
  padding: 5px 10px;
  border-radius: 2px;
  cursor: pointer;
  font-size: 12px;
  font-weight: 600;
  transition: background-color 150ms ease, color 150ms ease;
}}
.segmented button.active {{
  background: var(--accent);
  color: var(--canvas);
}}
.btn {{
  border: 1px solid var(--border);
  background: var(--elevated);
  color: var(--ink);
  padding: 6px 11px;
  border-radius: 3px;
  cursor: pointer;
  font-size: 12px;
  font-weight: 600;
  transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease;
}}
.btn:hover {{
  border-color: var(--accent);
  color: var(--accent);
}}
.btn-accent {{
  background: var(--accent);
  border-color: var(--accent);
  color: var(--canvas);
}}
.btn-accent:hover {{
  opacity: 0.92;
  color: var(--canvas);
}}
.btn-sm {{
  padding: 3px 7px;
  font-size: 11px;
  border-radius: 2px;
}}
.chart-drawer {{
  background: var(--panel);
  border-bottom: 1px solid var(--border);
  padding: 12px 16px;
  display: none;
}}
.chart-drawer.open {{
  display: block;
}}
.drawer-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 10px;
  align-items: end;
}}
.field {{
  display: flex;
  flex-direction: column;
  gap: 3px;
}}
.field label {{
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
  font-weight: 600;
}}
.field input, .field select {{
  background: var(--elevated);
  border: 1px solid var(--border);
  border-radius: 3px;
  padding: 5px 8px;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  min-width: 0;
}}
.drawer-actions {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--border);
}}
.preset-row {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}}
.error-banner {{
  margin-top: 8px;
  padding: 7px 10px;
  border-radius: 3px;
  border: 1px solid var(--retrograde);
  background: rgba(217, 107, 107, 0.12);
  color: var(--retrograde);
  font-size: 12px;
  display: none;
}}
.error-banner.visible {{
  display: block;
}}
.workspace {{
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(350px, 0.95fr);
  gap: 16px;
  padding: 14px 16px;
  flex: 1;
  align-items: start;
}}
@media (max-width: 1060px) {{
  .workspace {{
    grid-template-columns: 1fr;
  }}
}}
.stage-col {{
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}}
.stage-card {{
  background: transparent;
  border: none;
  border-radius: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  position: relative;
}}
#stage-svg-wrap {{
  width: 100%;
  max-width: 780px;
  display: flex;
  justify-content: center;
  align-items: center;
}}
#stage-svg-wrap svg {{
  width: 100%;
  height: auto;
  max-height: 76vh;
  display: block;
  user-select: none;
}}
.interactive-node {{
  cursor: pointer;
  transition: opacity 150ms ease;
}}
.interactive-node.dimmed {{
  opacity: 0.26;
}}
.interactive-node.selected circle.halo {{
  stroke: var(--accent);
  stroke-opacity: 0.85;
}}
.aspect-chord {{
  transition: stroke-opacity 150ms ease, stroke-width 150ms ease;
  cursor: pointer;
}}
.aspect-chord.dimmed {{
  stroke-opacity: 0.08 !important;
}}
.aspect-chord.highlighted {{
  stroke-opacity: 1 !important;
  stroke-width: 2.3 !important;
}}
.scrubber-card {{
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 3px;
  padding: 9px 12px;
  font-variant-numeric: tabular-nums;
  display: flex;
  flex-direction: column;
  gap: 8px;
}}
.scrubber-card.scrubber-collapsed {{
  padding: 7px 12px;
}}
.scrubber-card.scrubber-collapsed .scrubber-controls,
.scrubber-card.scrubber-collapsed .scrubber-slider-row,
.scrubber-card.scrubber-collapsed .step-row {{
  display: none;
}}
.scrubber-card:not(.scrubber-collapsed) #btn-expand-transits {{
  display: none;
}}
.scrubber-top {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}}
.scrubber-title {{
  font-size: 11.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--transit);
}}
.scrubber-controls {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}}
#transit-datetime {{
  background: var(--elevated);
  border: 1px solid var(--border);
  border-radius: 2px;
  padding: 2px 6px;
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}}
#sel-aspect-mode {{
  background: var(--elevated);
  border: 1px solid var(--border);
  border-radius: 2px;
  padding: 2px 6px;
  font-size: 11.5px;
}}
.scrubber-slider-row {{
  display: flex;
  align-items: center;
  gap: 10px;
}}
.scrubber-slider-row input[type="range"] {{
  flex: 1;
  accent-color: var(--transit);
  cursor: pointer;
}}
.step-row {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
}}
.sidebar-col {{
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 3px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  max-height: calc(100vh - 84px);
}}
@media (max-width: 1060px) {{
  .sidebar-col {{
    max-height: none;
  }}
}}
.sidebar-tabs {{
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  border-bottom: 1px solid var(--border);
  background: var(--elevated);
}}
.sidebar-tabs button {{
  border: none;
  background: transparent;
  padding: 10px 8px;
  font-size: 12px;
  font-weight: 700;
  color: var(--muted);
  cursor: pointer;
  border-bottom: 2px solid transparent;
  transition: color 150ms ease, border-color 150ms ease, background-color 150ms ease;
}}
.sidebar-tabs button.active {{
  color: var(--accent);
  border-bottom-color: var(--accent);
  background: var(--panel);
}}
.sidebar-body {{
  padding: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 0;
}}
.tab-pane {{
  display: none;
  flex-direction: column;
  gap: 0;
}}
.tab-pane.active {{
  display: flex;
}}
.card {{
  background: transparent;
  border: none;
  border-bottom: 1px solid var(--border);
  border-radius: 0;
  padding: 11px 12px;
}}
.card:last-child {{
  border-bottom: none;
}}
.card-h {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 7px;
  font-size: 11.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--accent);
}}
.toolbar-row {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 10px;
}}
.checkbox-pill {{
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--ink);
  cursor: pointer;
}}
.kv-grid {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 5px 10px;
  font-size: 12px;
}}
.kv-item {{
  display: flex;
  justify-content: space-between;
  gap: 6px;
  border-bottom: 1px dashed var(--border);
  padding-bottom: 3px;
}}
.kv-k {{ color: var(--muted); }}
.kv-v {{
  font-weight: 600;
  text-align: right;
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
  font-size: 11.5px;
}}
.badge {{
  display: inline-block;
  padding: 1px 5px;
  border-radius: 2px;
  font-size: 10px;
  font-weight: 700;
  border: 1px solid var(--border);
  background: var(--elevated);
  color: var(--ink);
}}
.badge-accent {{ border-color: var(--accent); color: var(--accent); }}
.badge-transit {{ border-color: var(--transit); color: var(--transit); }}
.badge-retro {{ border-color: var(--retrograde); color: var(--retrograde); }}
.badge-good {{ border-color: var(--asp-trine); color: var(--asp-trine); }}
.badge-warn {{ border-color: var(--asp-square); color: var(--asp-square); }}
.roster-grid {{
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}}
.roster-chip {{
  border: 1px solid var(--border);
  background: var(--elevated);
  border-radius: 3px;
  padding: 3px 7px;
  font-size: 11.5px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  transition: border-color 150ms ease, color 150ms ease, background-color 150ms ease;
}}
.roster-chip.active {{
  border-color: var(--accent);
  background: var(--canvas);
  color: var(--accent);
}}
table.mini {{
  width: 100%;
  border-collapse: collapse;
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
}}
table.mini th, table.mini td {{
  padding: 4px 5px;
  text-align: left;
  border-bottom: 1px solid var(--border);
}}
table.mini th {{
  color: var(--muted);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  font-weight: 600;
}}
table.mini tr.clickable {{ cursor: pointer; }}
table.mini tr.clickable:hover {{ background: var(--elevated); }}
.zr-grid {{
  display: grid;
  grid-template-columns: 1fr;
  gap: 8px;
}}
.zr-levels {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
}}
.zr-card {{
  background: var(--elevated);
  border: 1px solid var(--border);
  border-radius: 3px;
  padding: 6px 8px;
}}
.firdaria-bar {{
  display: flex;
  width: 100%;
  height: 24px;
  border-radius: 2px;
  overflow: hidden;
  border: 1px solid var(--border);
  margin: 6px 0;
}}
.firdaria-seg {{
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 10px;
  font-weight: 700;
  color: var(--ink);
  border-right: 1px solid var(--canvas);
  background: var(--elevated);
  overflow: hidden;
  white-space: nowrap;
}}
.firdaria-seg.active {{
  background: var(--accent);
  color: var(--canvas);
}}
.sav-strip {{
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 5px;
}}
.sav-cell {{
  background: var(--elevated);
  border: 1px solid var(--border);
  border-radius: 2px;
  padding: 5px 4px;
  text-align: center;
  font-variant-numeric: tabular-nums;
}}
.sav-cell.high {{ border-color: var(--asp-trine); }}
.sav-cell.low {{ border-color: var(--asp-square); }}
.dasha-node {{
  border: 1px solid var(--border);
  border-radius: 3px;
  background: var(--elevated);
  margin-bottom: 5px;
  overflow: hidden;
}}
.dasha-head {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 5px 8px;
  cursor: pointer;
  font-size: 11.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}}
.dasha-head.active {{
  color: var(--accent);
}}
.dasha-active {{
  color: var(--accent);
  font-weight: 600;
}}
.dasha-children {{
  display: none;
  padding: 4px 8px 6px 14px;
  border-top: 1px solid var(--border);
  background: var(--panel);
}}
.dasha-node.open > .dasha-children {{
  display: block;
}}
.muted {{ color: var(--muted); }}
.mono {{ font-family: var(--font-mono); font-variant-numeric: tabular-nums; }}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{
    transition-duration: 0.001ms !important;
    animation-duration: 0.001ms !important;
  }}
}}
"""


def _build_js() -> str:
    return r"""
(function () {
  "use strict";

  var PAYLOAD = window.__HOROSKOPOS_STUDIO__ || {};
  var CFG = window.__STUDIO_CONFIG__ || {};
  var THEMES = CFG.themes || {};
  var CONST = CFG.constants || {};
  var SIGNS = CONST.SIGNS || [];
  var SIGN_ABBR = CONST.SIGN_ABBR || {};
  var SIGN_GLYPHS = CONST.SIGN_GLYPHS || {};
  var SIGN_ELEMENTS = CONST.SIGN_ELEMENTS || {};
  var PLANET_GLYPHS = CONST.PLANET_GLYPHS || {};
  var VEDIC_ABBR = CONST.VEDIC_ABBR || {};
  var ASPECT_GLYPHS = CONST.ASPECT_GLYPHS || {};
  var LOT_GLYPHS = CONST.LOT_GLYPHS || {};
  var SOUTH_GRID_COORDS = CONST.SOUTH_GRID_COORDS || {};
  var LOT_SHORT = CONST.LOT_SHORT || {};
  var PRESETS = CONST.PRESETS || [];
  var OUTER_SET = new Set(["Uranus", "Neptune", "Pluto"]);
  var CARDINAL_ANGLES = ["ASC", "DSC", "MC", "IC"];
  var ASPECT_ANGLES = [
    ["conjunction", 0],
    ["sextile", 60],
    ["square", 90],
    ["trine", 120],
    ["opposition", 180]
  ];
  var ASPECT_MODE_KEYS = {
    degree: "aspects_degree_moiety",
    modern: "aspects_degree_modern",
    sign: "aspects_sign"
  };

  var STATE = {
    payload: PAYLOAD,
    theme: CFG.initialTheme || "astrolabe",
    serverMode: !!CFG.serverMode,
    view: "natal",
    vedicStyle: "north",
    vedicDivisional: "d1",
    aspectMode: "degree",
    showOuter: true,
    showLots: true,
    selectedId: null,
    hoveredId: null,
    activeTab: "inspector",
    transitEpochMs: null,
    transitPositions: null,
    transitAspects: null,
    transitIso: "",
    playing: false,
    speedSecPerSec: 86400,
    lastFrameTs: 0,
    rafId: null,
    transitTimer: null,
    transitReqSeq: 0,
    lastServerFetchMs: 0
  };

  function el(id) {
    return document.getElementById(id);
  }

  function esc(val) {
    return String(val == null ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function norm360(deg) {
    var v = Number(deg) % 360;
    return v < 0 ? v + 360 : v;
  }

  function sepDeg(a, b) {
    var d = Math.abs(norm360(a) - norm360(b));
    return d > 180 ? 360 - d : d;
  }

  function signOf(lon) {
    return Math.floor(norm360(lon) / 30) % 12;
  }

  function formatDegMin(lon) {
    var degInSign = norm360(lon) % 30;
    var totalMin = Math.min(Math.round(degInSign * 60), 30 * 60 - 1);
    var deg = Math.floor(totalMin / 60);
    var min = totalMin % 60;
    return String(deg).padStart(2, "0") + "°" + String(min).padStart(2, "0") + "'";
  }

  function formatDms(lon) {
    var degInSign = norm360(lon) % 30;
    var totalSec = Math.min(Math.round(degInSign * 3600), 30 * 3600 - 1);
    var deg = Math.floor(totalSec / 3600);
    var rem = totalSec % 3600;
    var min = Math.floor(rem / 60);
    var sec = rem % 60;
    return (
      String(deg).padStart(2, "0") + "°" +
      String(min).padStart(2, "0") + "'" +
      String(sec).padStart(2, "0") + '"'
    );
  }

  function currentTheme() {
    return THEMES[STATE.theme] || THEMES.astrolabe;
  }

  function angleLon(angles, key, fallback) {
    var raw = angles && angles[key];
    if (raw && typeof raw === "object" && raw.lon != null) return Number(raw.lon);
    if (typeof raw === "number") return raw;
    return fallback !== undefined ? fallback : null;
  }

  function wheelXY(lon, ascLon, r, cx, cy) {
    var cX = cx == null ? 450 : cx;
    var cY = cy == null ? 450 : cy;
    var theta = ((180.0 - (Number(lon) - Number(ascLon))) * Math.PI) / 180.0;
    return [cX + r * Math.cos(theta), cY + r * Math.sin(theta)];
  }

  function sectorPath(lon1, lon2, ascLon, rInner, rOuter) {
    var o1 = wheelXY(lon1, ascLon, rOuter);
    var o2 = wheelXY(lon2, ascLon, rOuter);
    var i2 = wheelXY(lon2, ascLon, rInner);
    var i1 = wheelXY(lon1, ascLon, rInner);
    var largeArc = norm360(lon2 - lon1) > 180 ? 1 : 0;
    return (
      "M " + o1[0].toFixed(2) + " " + o1[1].toFixed(2) +
      " A " + rOuter.toFixed(2) + " " + rOuter.toFixed(2) + " 0 " + largeArc + " 0 " + o2[0].toFixed(2) + " " + o2[1].toFixed(2) +
      " L " + i2[0].toFixed(2) + " " + i2[1].toFixed(2) +
      " A " + rInner.toFixed(2) + " " + rInner.toFixed(2) + " 0 " + largeArc + " 1 " + i1[0].toFixed(2) + " " + i1[1].toFixed(2) + " Z"
    );
  }

  function pavaNonDecreasing(vals) {
    var blocks = [];
    for (var i = 0; i < vals.length; i++) {
      blocks.push([vals[i], 1.0]);
      while (blocks.length >= 2) {
        var b1 = blocks[blocks.length - 2];
        var b2 = blocks[blocks.length - 1];
        if (b1[0] / b1[1] > b2[0] / b2[1]) {
          blocks.pop();
          b1[0] += b2[0];
          b1[1] += b2[1];
        } else {
          break;
        }
      }
    }
    var out = [];
    for (var j = 0; j < blocks.length; j++) {
      var mean = blocks[j][0] / blocks[j][1];
      for (var k = 0; k < blocks[j][1]; k++) out.push(mean);
    }
    return out;
  }

  function spreadAngles(items, minSepDeg) {
    var n = items.length;
    if (n === 0) return [];
    var sorted = items
      .map(function (it) { return [it[0], norm360(it[1])]; })
      .sort(function (a, b) { return a[1] - b[1]; });
    if (n === 1) return sorted;

    var effSep = Math.min(minSepDeg, 350.0 / n);
    var maxGap = -1;
    var maxIdx = 0;
    for (var i = 0; i < n; i++) {
      var gap = norm360(sorted[(i + 1) % n][1] - sorted[i][1]);
      if (gap > maxGap) {
        maxGap = gap;
        maxIdx = i;
      }
    }
    var start = (maxIdx + 1) % n;
    var rotItems = sorted.slice(start).concat(sorted.slice(0, start));
    var rotRaw = [];
    for (var idx = 0; idx < n; idx++) {
      var val = rotItems[idx][1];
      if (idx > 0) {
        while (val < rotRaw[idx - 1]) val += 360.0;
      }
      rotRaw.push(val);
    }
    var z = rotRaw.map(function (v, idx2) { return v - idx2 * effSep; });
    var u = [];
    for (var iter = 0; iter < 60; iter++) {
      z = pavaNonDecreasing(z);
      u = z.map(function (zv, idx3) { return zv + idx3 * effSep; });
      var wrapGap = (u[0] + 360.0) - u[n - 1];
      if (wrapGap >= effSep - 1e-9) break;
      var shift = (effSep - wrapGap) * 0.5;
      z[0] += shift;
      z[n - 1] -= shift;
    }
    var placedRot = rotItems.map(function (it, idx4) { return [it[0], norm360(u[idx4])]; });
    return placedRot.slice(n - start).concat(placedRot.slice(0, n - start));
  }

  function houseMidpoints(cusps, isReversed) {
    var n = cusps.length;
    var mids = [];
    for (var i = 0; i < n; i++) {
      var c1 = norm360(cusps[i]);
      var c2 = norm360(cusps[(i + 1) % n]);
      if (isReversed) {
        var arcR = norm360(c1 - c2);
        mids.push(norm360(c1 - arcR / 2.0));
      } else {
        var arcF = norm360(c2 - c1);
        mids.push(norm360(c1 + arcF / 2.0));
      }
    }
    return mids;
  }

  function renderBackdrop(t, size, isWheel) {
    var parts = [];
    var cx = size / 2.0;
    if (t.name === "astrolabe") {
      parts.push('<rect width="' + size + '" height="' + size + '" fill="' + t.canvas + '"/>');
      if (isWheel) {
        parts.push("<defs>");
        parts.push(
          '<radialGradient id="astrolabe-plate" cx="50%" cy="50%" r="50%">' +
          '<stop offset="0%" stop-color="' + t.wheel_bg + '" stop-opacity="0.92"/>' +
          '<stop offset="72%" stop-color="' + t.wheel_bg + '" stop-opacity="0.55"/>' +
          '<stop offset="100%" stop-color="' + t.canvas + '" stop-opacity="1"/>' +
          "</radialGradient>"
        );
        parts.push("</defs>");
        parts.push('<circle cx="' + cx + '" cy="' + cx + '" r="442" fill="url(#astrolabe-plate)"/>');
        [[442, 0.28], [434, 0.38], [422, 0.24]].forEach(function (ring) {
          parts.push(
            '<circle cx="' + cx + '" cy="' + cx + '" r="' + ring[0] +
            '" fill="none" stroke="' + t.gold_hairline + '" stroke-width="0.7" stroke-opacity="' + ring[1] + '"/>'
          );
        });
      } else {
        parts.push('<rect x="10" y="10" width="' + (size - 20) + '" height="' + (size - 20) + '" fill="none" stroke="' + t.border + '" stroke-width="1.1" stroke-opacity="0.7"/>');
        parts.push('<rect x="15" y="15" width="' + (size - 30) + '" height="' + (size - 30) + '" fill="none" stroke="' + t.gold_hairline + '" stroke-width="0.75" stroke-opacity="0.45"/>');
      }
    } else {
      parts.push('<rect width="' + size + '" height="' + size + '" fill="' + t.canvas + '"/>');
      parts.push('<rect x="10" y="10" width="' + (size - 20) + '" height="' + (size - 20) + '" fill="none" stroke="' + t.ink + '" stroke-width="1.2" stroke-opacity="0.55"/>');
      parts.push('<rect x="15" y="15" width="' + (size - 30) + '" height="' + (size - 30) + '" fill="none" stroke="' + t.gold_hairline + '" stroke-width="0.8" stroke-opacity="0.75"/>');
      if (isWheel) {
        parts.push('<circle cx="' + cx + '" cy="' + cx + '" r="442" fill="none" stroke="' + t.gold_hairline + '" stroke-width="0.9" stroke-opacity="0.5"/>');
      }
    }
    return parts.join("");
  }

  function renderZodiacRing(t, ascLon, rInner, rOuter, rGlyph, rAbbr) {
    var elemOpacity = t.mode === "dark" ? "0.11" : "0.09";
    var borderCol = t.mode === "dark" ? t.gold_hairline : t.ink;
    var out = ['<g id="zodiac-ring">'];
    out.push('<circle cx="450" cy="450" r="' + rOuter.toFixed(2) + '" fill="' + t.wheel_ring + '" stroke="' + borderCol + '" stroke-width="1.4" stroke-opacity="0.85"/>');
    if (t.name === "manuscript") {
      out.push('<circle cx="450" cy="450" r="' + (rOuter + 3.5).toFixed(2) + '" fill="none" stroke="' + t.ink + '" stroke-width="0.9" stroke-opacity="0.65"/>');
    }
    SIGNS.forEach(function (sign, idx) {
      var lon1 = idx * 30.0;
      var lon2 = lon1 + 30.0;
      var elemCol = t.elements[SIGN_ELEMENTS[sign]];
      out.push('<path d="' + sectorPath(lon1, lon2, ascLon, rInner, rOuter) + '" fill="' + elemCol + '" fill-opacity="' + elemOpacity + '" stroke="' + t.hairline + '" stroke-width="0.8"/>');
      var p1 = wheelXY(lon1, ascLon, rInner);
      var p2 = wheelXY(lon1, ascLon, rOuter);
      out.push('<line x1="' + p1[0].toFixed(2) + '" y1="' + p1[1].toFixed(2) + '" x2="' + p2[0].toFixed(2) + '" y2="' + p2[1].toFixed(2) + '" stroke="' + t.hairline + '" stroke-width="1.1"/>');
      var midLon = lon1 + 15.0;
      var gxy = wheelXY(midLon, ascLon, rGlyph);
      out.push('<text x="' + gxy[0].toFixed(2) + '" y="' + gxy[1].toFixed(2) + '" text-anchor="middle" dominant-baseline="central" font-size="18" fill="' + elemCol + '">' + esc(SIGN_GLYPHS[sign] || "") + "</text>");
      var axy = wheelXY(midLon, ascLon, rAbbr);
      out.push('<text x="' + axy[0].toFixed(2) + '" y="' + axy[1].toFixed(2) + '" text-anchor="middle" dominant-baseline="central" font-size="8.5" font-weight="600" letter-spacing="0.8" fill="' + t.muted + '">' + esc((SIGN_ABBR[sign] || sign.slice(0, 3)).toUpperCase()) + "</text>");
    });
    for (var deg = 0; deg < 360; deg++) {
      if (deg % 30 === 0) continue;
      var tickLen = 4.5, width = 0.6, op = 0.48;
      if (deg % 10 === 0) { tickLen = 12.0; width = 1.2; op = 0.9; }
      else if (deg % 5 === 0) { tickLen = 8.0; width = 0.95; op = 0.75; }
      var t1 = wheelXY(deg, ascLon, rInner);
      var t2 = wheelXY(deg, ascLon, rInner + tickLen);
      out.push('<line x1="' + t1[0].toFixed(2) + '" y1="' + t1[1].toFixed(2) + '" x2="' + t2[0].toFixed(2) + '" y2="' + t2[1].toFixed(2) + '" stroke="' + t.degree_tick + '" stroke-width="' + width + '" stroke-opacity="' + op + '"/>');
    }
    out.push('<circle cx="450" cy="450" r="' + rInner.toFixed(2) + '" fill="' + t.wheel_bg + '" stroke="' + borderCol + '" stroke-width="1.3" stroke-opacity="0.85"/>');
    out.push("</g>");
    return out.join("");
  }

  function renderHousesAndAngles(t, houses, angles, ascLon, opts) {
    var cusps = (houses && houses.cusps) || [];
    var isReversed = !!(houses && houses.reversed);
    var isGauquelin = !!(houses && houses.is_gauquelin) || cusps.length === 36;
    var out = ['<g id="houses-and-angles">'];
    out.push('<circle cx="450" cy="450" r="' + opts.rNumOuter.toFixed(2) + '" fill="none" stroke="' + t.hairline + '" stroke-width="0.85" stroke-opacity="0.75"/>');
    out.push('<circle cx="450" cy="450" r="' + opts.rInner.toFixed(2) + '" fill="none" stroke="' + t.hairline + '" stroke-width="1.1"/>');

    if (cusps.length > 0) {
      var mids = houseMidpoints(cusps, isReversed);
      cusps.forEach(function (cuspLon, idx) {
        var p1 = wheelXY(cuspLon, ascLon, opts.rInner);
        var p2 = wheelXY(cuspLon, ascLon, opts.rCuspOuter);
        var card = isGauquelin ? (idx % 9 === 0) : (idx === 0 || idx === 3 || idx === 6 || idx === 9);
        var sw = isGauquelin ? (card ? "1.2" : "0.65") : (card ? "1.3" : "0.85");
        var op = isGauquelin ? (card ? "0.85" : "0.55") : (card ? "0.85" : "0.65");
        out.push('<line x1="' + p1[0].toFixed(2) + '" y1="' + p1[1].toFixed(2) + '" x2="' + p2[0].toFixed(2) + '" y2="' + p2[1].toFixed(2) + '" stroke="' + t.cusp_line + '" stroke-width="' + sw + '" stroke-opacity="' + op + '"/>');
      });
      var fsz = isGauquelin ? "8" : "10.5";
      mids.forEach(function (midLon, idx) {
        var nxy = wheelXY(midLon, ascLon, opts.rNum);
        out.push('<text x="' + nxy[0].toFixed(2) + '" y="' + nxy[1].toFixed(2) + '" text-anchor="middle" dominant-baseline="central" font-size="' + fsz + '" font-weight="600" fill="' + t.muted + '">' + (idx + 1) + "</text>");
      });
    }

    CARDINAL_ANGLES.forEach(function (key) {
      var lon = angleLon(angles, key);
      if (lon == null) return;
      var p1 = wheelXY(lon, ascLon, opts.rInner);
      var p2 = wheelXY(lon, ascLon, opts.rAngleTip);
      out.push('<g class="interactive-node" data-node-id="angle:' + esc(key) + '">');
      out.push('<line x1="' + p1[0].toFixed(2) + '" y1="' + p1[1].toFixed(2) + '" x2="' + p2[0].toFixed(2) + '" y2="' + p2[1].toFixed(2) + '" stroke="' + t.angle_line + '" stroke-width="1.9" stroke-opacity="0.92"/>');
      var theta = ((180.0 - (lon - ascLon)) * Math.PI) / 180.0;
      var ux = Math.cos(theta), uy = Math.sin(theta), px = -uy, py = ux;
      var tipX = 450 + (opts.rAngleTip + 2) * ux, tipY = 450 + (opts.rAngleTip + 2) * uy;
      var b1X = 450 + (opts.rAngleTip - 7) * ux + 4 * px, b1Y = 450 + (opts.rAngleTip - 7) * uy + 4 * py;
      var b2X = 450 + (opts.rAngleTip - 7) * ux - 4 * px, b2Y = 450 + (opts.rAngleTip - 7) * uy - 4 * py;
      out.push('<polygon points="' + tipX.toFixed(2) + "," + tipY.toFixed(2) + " " + b1X.toFixed(2) + "," + b1Y.toFixed(2) + " " + b2X.toFixed(2) + "," + b2Y.toFixed(2) + '" fill="' + t.angle_line + '"/>');
      var lxy = wheelXY(lon, ascLon, opts.rAngleLabel);
      out.push('<circle class="halo" cx="' + lxy[0].toFixed(2) + '" cy="' + lxy[1].toFixed(2) + '" r="14" fill="transparent" stroke="transparent" stroke-width="1.5"/>');
      out.push('<text x="' + lxy[0].toFixed(2) + '" y="' + lxy[1].toFixed(2) + '" text-anchor="middle" dominant-baseline="central" font-size="10.5" font-weight="700" fill="' + t.angle_line + '">' + esc(key) + "</text>");
      out.push("<title>" + esc(key + " " + formatDms(lon) + " " + SIGNS[signOf(lon)]) + "</title>");
      out.push("</g>");
    });
    out.push("</g>");
    return out.join("");
  }

  function renderPlanetRing(t, positions, ascLon, opts) {
    var filtered = [];
    Object.keys(positions || {}).forEach(function (name) {
      if (opts.showOuter || !OUTER_SET.has(name)) {
        filtered.push([name, Number(positions[name].lon)]);
      }
    });
    var spread = spreadAngles(filtered, opts.minSepDeg);
    var step = opts.tickInward ? -6.0 : 6.0;
    var glyphEdge = opts.rGlyph + (opts.tickInward ? 11.0 : -11.0);
    var prefix = opts.prefix || "natal:";
    var out = ['<g id="' + esc(opts.groupId) + '">'];
    spread.forEach(function (pair) {
      var name = pair[0];
      var placedLon = pair[1];
      var info = positions[name];
      var rawLon = Number(info.lon);
      var retro = !!info.retrograde;
      var glyph = PLANET_GLYPHS[name] || name.slice(0, 2);
      var degLabel = formatDegMin(rawLon);
      var dms = info.dms || degLabel;
      var signName = info.sign || SIGNS[signOf(rawLon)];
      var t1 = wheelXY(rawLon, ascLon, opts.rTickEdge);
      var t2 = wheelXY(rawLon, ascLon, opts.rTickEdge + step);
      var ge = wheelXY(placedLon, ascLon, glyphEdge);
      var gxy = wheelXY(placedLon, ascLon, opts.rGlyph);
      var lxy = wheelXY(placedLon, ascLon, opts.rLabel);
      var nodeId = prefix + name;

      out.push('<g class="interactive-node" data-node-id="' + esc(nodeId) + '">');
      out.push('<title>' + esc(name + " " + dms + " " + signName + (retro ? " (R)" : "")) + "</title>");
      out.push('<polyline points="' + t1[0].toFixed(2) + "," + t1[1].toFixed(2) + " " + t2[0].toFixed(2) + "," + t2[1].toFixed(2) + " " + ge[0].toFixed(2) + "," + ge[1].toFixed(2) + '" fill="none" stroke="' + opts.glyphColor + '" stroke-width="0.75" stroke-opacity="0.55"/>');
      out.push('<circle class="halo" cx="' + gxy[0].toFixed(2) + '" cy="' + gxy[1].toFixed(2) + '" r="14" fill="transparent" stroke="transparent" stroke-width="1.5"/>');
      out.push('<text x="' + gxy[0].toFixed(2) + '" y="' + gxy[1].toFixed(2) + '" text-anchor="middle" dominant-baseline="central" font-size="' + opts.glyphSize + '" fill="' + opts.glyphColor + '">' + esc(glyph) + "</text>");
      if (retro) {
        out.push('<text x="' + (gxy[0] + opts.glyphSize * 0.56).toFixed(2) + '" y="' + (gxy[1] - opts.glyphSize * 0.28).toFixed(2) + '" text-anchor="start" dominant-baseline="central" font-size="8.5" font-weight="700" fill="' + t.retrograde + '">℞</text>');
      }
      out.push('<text x="' + lxy[0].toFixed(2) + '" y="' + lxy[1].toFixed(2) + '" text-anchor="middle" dominant-baseline="central" font-size="' + opts.labelSize + '" fill="' + t.muted + '">' + esc(degLabel) + "</text>");
      out.push("</g>");
    });
    out.push("</g>");
    return out.join("");
  }

  function renderLotsRing(t, lots, ascLon, rInner, rLot) {
    var keys = Object.keys(lots || {});
    if (keys.length === 0) return "";
    var items = keys.map(function (k) { return [k, Number(lots[k].lon)]; });
    var spread = spreadAngles(items, 6.0);
    var out = ['<g id="hermetic-lots">'];
    out.push('<circle cx="450" cy="450" r="' + rInner.toFixed(2) + '" fill="none" stroke="' + t.hairline + '" stroke-width="0.75" stroke-dasharray="2 3" stroke-opacity="0.65"/>');
    spread.forEach(function (pair) {
      var name = pair[0];
      var placedLon = pair[1];
      var info = lots[name];
      var rawLon = Number(info.lon);
      var glyph = LOT_GLYPHS[name] || "◇";
      var shortName = LOT_SHORT[name] || name.slice(0, 2);
      var p1 = wheelXY(rawLon, ascLon, rInner);
      var p2 = wheelXY(placedLon, ascLon, rLot - 7.0);
      var lxy = wheelXY(placedLon, ascLon, rLot);
      out.push('<g class="interactive-node" data-node-id="lot:' + esc(name) + '">');
      out.push('<title>' + esc("Lot of " + name + ": " + (info.pos || formatDegMin(rawLon))) + "</title>");
      out.push('<line x1="' + p1[0].toFixed(2) + '" y1="' + p1[1].toFixed(2) + '" x2="' + p2[0].toFixed(2) + '" y2="' + p2[1].toFixed(2) + '" stroke="' + t.gold_hairline + '" stroke-width="0.65" stroke-opacity="0.5"/>');
      out.push('<circle class="halo" cx="' + lxy[0].toFixed(2) + '" cy="' + lxy[1].toFixed(2) + '" r="11" fill="transparent" stroke="transparent" stroke-width="1.3"/>');
      out.push('<text x="' + lxy[0].toFixed(2) + '" y="' + lxy[1].toFixed(2) + '" text-anchor="middle" dominant-baseline="central" font-size="10.5" fill="' + t.gold_hairline + '">' + esc(glyph) + "</text>");
      out.push('<text x="' + (lxy[0] + 7.5).toFixed(2) + '" y="' + (lxy[1] + 4.0).toFixed(2) + '" text-anchor="start" dominant-baseline="central" font-size="6.8" fill="' + t.muted + '">' + esc(shortName) + "</text>");
      out.push("</g>");
    });
    out.push("</g>");
    return out.join("");
  }

  function resolveEndpointLon(name, positions, angles, lots) {
    if (positions && positions[name]) return Number(positions[name].lon);
    var al = angleLon(angles, name);
    if (al != null) return al;
    if (lots && lots[name]) return Number(lots[name].lon);
    return null;
  }

  function endpointNodeId(name, positions, angles, lots) {
    if (positions && positions[name]) return "natal:" + name;
    if (angleLon(angles, name) != null) return "angle:" + name;
    if (lots && lots[name]) return "lot:" + name;
    return "natal:" + name;
  }

  function renderNatalAspects(t, aspects, positions, angles, lots, ascLon, rAspect, showOuter) {
    var out = ['<g id="aspect-web">'];
    (aspects || []).forEach(function (asp) {
      var a = String(asp.a || "");
      var b = String(asp.b || "");
      if (!showOuter && (OUTER_SET.has(a) || OUTER_SET.has(b))) return;
      var lonA = resolveEndpointLon(a, positions, angles, lots);
      var lonB = resolveEndpointLon(b, positions, angles, lots);
      if (lonA == null || lonB == null) return;
      var kind = String(asp.kind || "");
      var col = (t.aspects && t.aspects[kind]) || t.muted;
      var isDashed = !!asp.out_of_sign || asp.within_orb === false;
      var p1 = wheelXY(lonA, ascLon, rAspect - 2.0);
      var p2 = wheelXY(lonB, ascLon, rAspect - 2.0);
      var idA = endpointNodeId(a, positions, angles, lots);
      var idB = endpointNodeId(b, positions, angles, lots);
      out.push(
        '<line class="aspect-chord" data-a="' + esc(idA) + '" data-b="' + esc(idB) + '"' +
        ' x1="' + p1[0].toFixed(2) + '" y1="' + p1[1].toFixed(2) + '" x2="' + p2[0].toFixed(2) + '" y2="' + p2[1].toFixed(2) + '"' +
        ' stroke="' + col + '" stroke-width="' + (isDashed ? "0.95" : "1.25") + '"' +
        ' stroke-opacity="' + (isDashed ? "0.5" : "0.8") + '"' +
        (isDashed ? ' stroke-dasharray="4 4"' : "") + ">" +
        "<title>" + esc(a + " " + kind + " " + b + " (orb " + asp.orb + "°)") + "</title></line>"
      );
    });
    out.push("</g>");
    return out.join("");
  }

  function renderBiwheelAspects(t, aspects, ascLon, rAspect, showOuter) {
    var out = ['<g id="biwheel-aspects">'];
    (aspects || []).forEach(function (asp) {
      var tName = String(asp.transit || "");
      var nName = String(asp.natal || "");
      if (!showOuter && (OUTER_SET.has(tName) || OUTER_SET.has(nName))) return;
      if (asp.transit_lon == null || asp.natal_lon == null) return;
      var kind = String(asp.aspect || "");
      var col = (t.aspects && t.aspects[kind]) || t.muted;
      var applying = asp.applying !== false;
      var p1 = wheelXY(asp.transit_lon, ascLon, rAspect - 2.0);
      var p2 = wheelXY(asp.natal_lon, ascLon, rAspect - 2.0);
      var idB = (nName === "ASC" || nName === "MC") ? ("angle:" + nName) : ("natal:" + nName);
      out.push(
        '<line class="aspect-chord" data-a="transit:' + esc(tName) + '" data-b="' + esc(idB) + '"' +
        ' x1="' + p1[0].toFixed(2) + '" y1="' + p1[1].toFixed(2) + '" x2="' + p2[0].toFixed(2) + '" y2="' + p2[1].toFixed(2) + '"' +
        ' stroke="' + col + '" stroke-width="' + (applying ? "1.25" : "0.95") + '"' +
        ' stroke-opacity="' + (applying ? "0.82" : "0.52") + '"' +
        (applying ? "" : ' stroke-dasharray="4 3"') + ">" +
        "<title>" + esc("Tr " + tName + " " + kind + " Na " + nName + " (" + asp.orb + "° " + (applying ? "applying" : "separating") + ")") + "</title></line>"
      );
    });
    out.push("</g>");
    return out.join("");
  }

  function renderCornerLegend(t, payload, subtitleRight, transitIso) {
    var meta = payload.meta || {};
    var houses = payload.houses || {};
    var settings = meta.settings || {};
    var name = String(meta.name || "Chart");
    var localTime = String(meta.local_time || "");
    var coord = (typeof meta.lat === "number" && typeof meta.lon === "number")
      ? meta.lat.toFixed(2) + "°, " + meta.lon.toFixed(2) + "°"
      : "";
    var sysName = String(houses.system_name || houses.system_used || "");
    var zodiac = String(settings.zodiac || "tropical");
    zodiac = zodiac.charAt(0).toUpperCase() + zodiac.slice(1);
    var zLabel = settings.ayanamsa ? (zodiac + " (" + settings.ayanamsa + ")") : zodiac;
    var persp = String(settings.perspective || "geocentric");
    persp = persp.charAt(0).toUpperCase() + persp.slice(1);
    var badge = houses.is_gauquelin ? "Gauquelin 36-sector" : (houses.reversed ? "Polar reversed cusps" : "");

    var out = ['<g id="corner-legend">'];
    out.push('<text x="24" y="30" font-size="14" font-weight="700" fill="' + t.ink + '">' + esc(name) + "</text>");
    out.push('<text x="24" y="47" font-size="9.5" fill="' + t.muted + '">' + esc([localTime, coord].filter(Boolean).join(" · ")) + "</text>");
    if (transitIso) {
      out.push('<text x="24" y="62" font-size="9.5" font-weight="600" fill="' + t.transit + '">Transit: ' + esc(transitIso) + "</text>");
    }
    out.push('<text x="876" y="30" text-anchor="end" font-size="11" font-weight="600" fill="' + t.accent + '">' + esc(sysName) + "</text>");
    out.push('<text x="876" y="46" text-anchor="end" font-size="9.5" fill="' + t.muted + '">' + esc(zLabel + " · " + persp + " · " + subtitleRight) + "</text>");
    if (badge) {
      out.push('<rect x="738" y="56" width="138" height="19" rx="2" fill="' + t.elevated + '" stroke="' + t.accent + '" stroke-width="0.9"/>');
      out.push('<text x="807" y="66" text-anchor="middle" dominant-baseline="central" font-size="8.8" font-weight="600" fill="' + t.accent + '">' + esc(badge) + "</text>");
    }
    var xCur = 24;
    ["conjunction", "trine", "sextile", "square", "opposition"].forEach(function (kind) {
      var col = (t.aspects && t.aspects[kind]) || t.muted;
      var glyph = ASPECT_GLYPHS[kind] || "*";
      out.push('<text x="' + xCur + '" y="876" font-size="10.5" fill="' + col + '">' + esc(glyph + " " + kind.charAt(0).toUpperCase() + kind.slice(1)) + "</text>");
      xCur += 74;
    });
    if (transitIso) {
      out.push('<text x="876" y="861" text-anchor="end" font-size="9.5" fill="' + t.ink + '">Inner: Natal  <tspan fill="' + t.transit + '">■ Outer: Transit</tspan></text>');
    }
    out.push('<text x="876" y="877" text-anchor="end" font-size="9" fill="' + t.muted + '">' + esc("horoskopos-studio · " + t.label) + "</text>");
    out.push("</g>");
    return out.join("");
  }

  function renderNatalSvgDom() {
    var t = currentTheme();
    var p = STATE.payload || {};
    var angles = p.angles || {};
    var houses = p.houses || {};
    var positions = p.positions || {};
    var trad = p.traditional || {};
    var lots = STATE.showLots ? (trad.lots || {}) : {};
    var aspKey = ASPECT_MODE_KEYS[STATE.aspectMode] || "aspects_degree_moiety";
    var aspects = trad[aspKey] || [];
    var ascLon = angleLon(angles, "ASC", 0.0) || 0.0;

    return (
      '<svg id="stage-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 900" font-family="DejaVu Sans, Noto Sans, Segoe UI, system-ui, sans-serif">' +
      renderBackdrop(t, 900, true) +
      renderZodiacRing(t, ascLon, 352, 408, 388, 368) +
      renderHousesAndAngles(t, houses, angles, ascLon, {
        rInner: 184, rNumOuter: 252, rCuspOuter: 352, rNum: 235, rAngleTip: 418, rAngleLabel: 433
      }) +
      (STATE.showLots ? renderLotsRing(t, lots, ascLon, 184, 202) : "") +
      renderNatalAspects(t, aspects, positions, angles, lots, ascLon, 184, STATE.showOuter) +
      renderPlanetRing(t, positions, ascLon, {
        groupId: "natal-planets", prefix: "natal:", showOuter: STATE.showOuter,
        rTickEdge: 352, rGlyph: 308, rLabel: 276, minSepDeg: 8.5,
        glyphColor: t.ink, glyphSize: 16, labelSize: 8.5, tickInward: true
      }) +
      renderCornerLegend(t, p, "Aspects: " + STATE.aspectMode, "") +
      "</svg>"
    );
  }

  function renderBiwheelSvgDom() {
    var t = currentTheme();
    var p = STATE.payload || {};
    var angles = p.angles || {};
    var houses = p.houses || {};
    var positions = p.positions || {};
    var tPositions = STATE.transitPositions || (p.transit && p.transit.positions) || {};
    var tAspects = STATE.transitAspects || (p.transit && p.transit.aspects) || [];
    var tIso = STATE.transitIso || (p.transit && p.transit.iso) || "";
    var ascLon = angleLon(angles, "ASC", 0.0) || 0.0;

    return (
      '<svg id="stage-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 900" font-family="DejaVu Sans, Noto Sans, Segoe UI, system-ui, sans-serif">' +
      renderBackdrop(t, 900, true) +
      '<circle cx="450" cy="450" r="436" fill="none" stroke="' + t.transit + '" stroke-width="1.1" stroke-opacity="0.45"/>' +
      '<circle cx="450" cy="450" r="398" fill="none" stroke="' + t.hairline + '" stroke-width="0.7" stroke-opacity="0.6"/>' +
      renderZodiacRing(t, ascLon, 342, 394, 374, 357) +
      renderHousesAndAngles(t, houses, angles, ascLon, {
        rInner: 186, rNumOuter: 214, rCuspOuter: 342, rNum: 200, rAngleTip: 394, rAngleLabel: 444
      }) +
      renderBiwheelAspects(t, tAspects, ascLon, 186, STATE.showOuter) +
      renderPlanetRing(t, positions, ascLon, {
        groupId: "natal-planets", prefix: "natal:", showOuter: STATE.showOuter,
        rTickEdge: 342, rGlyph: 304, rLabel: 274, minSepDeg: 8.5,
        glyphColor: t.ink, glyphSize: 15, labelSize: 8.0, tickInward: true
      }) +
      renderPlanetRing(t, tPositions, ascLon, {
        groupId: "transit-planets", prefix: "transit:", showOuter: STATE.showOuter,
        rTickEdge: 394, rGlyph: 413, rLabel: 429, minSepDeg: 8.0,
        glyphColor: t.transit, glyphSize: 14, labelSize: 7.8, tickInward: false
      }) +
      renderCornerLegend(t, p, "Biwheel Transits", tIso) +
      "</svg>"
    );
  }

  function vedicPlanetTokens(planets, d1RetroMap, showDegrees) {
    return (planets || []).map(function (p) {
      var body = String(p.body || "");
      var abbr = VEDIC_ABBR[body] || body.slice(0, 2);
      var retro = p.retrograde != null ? !!p.retrograde : !!d1RetroMap[body];
      var parts = [abbr];
      if (showDegrees && p.sign_degrees != null) {
        parts.push(String(Math.floor(Number(p.sign_degrees))).padStart(2, "0") + "°");
      }
      if (retro) parts.push("(R)");
      return [parts.join(" "), retro];
    });
  }

  function renderVedicNorthGroup(t, payload, vedic, divisional) {
    var div = vedic[divisional];
    var houses = div.houses;
    var planets = div.planets;
    var d1Retro = {};
    vedic.d1.planets.forEach(function (p) { d1Retro[p.body] = !!p.retrograde; });
    var byHouse = {};
    for (var h = 1; h <= 12; h++) byHouse[h] = [];
    planets.forEach(function (p) { byHouse[p.house].push(p); });

    var meta = payload.meta || {};
    var ayan = vedic.ayanamsa || {};
    var ayanStr = (ayan.name ? ayan.name.charAt(0).toUpperCase() + ayan.name.slice(1) : "Lahiri") + " " + Number(ayan.value || 0).toFixed(2) + "°";
    var asc = div.ascendant;
    var divTitle = divisional === "d1" ? "D1 Rashi" : "D9 Navamsa";
    var lagnaSub = "Lagna: " + asc.sign + (divisional === "d1" && asc.dms ? (" " + asc.dms + " · " + (asc.nakshatra || "") + " P" + (asc.pada || "")) : "");
    var x0 = 40, y0 = 68, s = 540, x1 = x0 + s, y1 = y0 + s, xm = x0 + s / 2, ym = y0 + s / 2, q = s / 4;
    var top = [xm, y0], left = [x0, ym], bottom = [xm, y1], right = [x1, ym], center = [xm, ym];
    var tlMid = [x0 + q, y0 + q], blMid = [x0 + q, y1 - q], brMid = [x1 - q, y1 - q], trMid = [x1 - q, y0 + q];
    var tl = [x0, y0], bl = [x0, y1], br = [x1, y1], tr = [x1, y0];
    var polys = [
      { house: 1, pts: [top, tlMid, center, trMid], rxy: [xm, ym - 24], bxy: [xm, y0 + q - 4] },
      { house: 2, pts: [tl, top, tlMid], rxy: [x0 + q, y0 + q - 18], bxy: [x0 + q, y0 + 26] },
      { house: 3, pts: [tl, tlMid, left], rxy: [x0 + q - 20, y0 + q], bxy: [x0 + 36, y0 + q] },
      { house: 4, pts: [left, blMid, center, tlMid], rxy: [xm - 24, ym], bxy: [x0 + q - 4, ym] },
      { house: 5, pts: [left, bl, blMid], rxy: [x0 + q - 20, y1 - q], bxy: [x0 + 36, y1 - q] },
      { house: 6, pts: [blMid, bl, bottom], rxy: [x0 + q, y1 - q + 18], bxy: [x0 + q, y1 - 28] },
      { house: 7, pts: [bottom, brMid, center, blMid], rxy: [xm, ym + 24], bxy: [xm, y1 - q + 4] },
      { house: 8, pts: [bottom, br, brMid], rxy: [x1 - q, y1 - q + 18], bxy: [x1 - q, y1 - 28] },
      { house: 9, pts: [brMid, br, right], rxy: [x1 - q + 20, y1 - q], bxy: [x1 - 36, y1 - q] },
      { house: 10, pts: [right, trMid, center, brMid], rxy: [xm + 24, ym], bxy: [x1 - q + 4, ym] },
      { house: 11, pts: [trMid, tr, right], rxy: [x1 - q + 20, y0 + q], bxy: [x1 - 36, y0 + q] },
      { house: 12, pts: [top, tr, trMid], rxy: [x1 - q, y0 + q - 18], bxy: [x1 - q, y0 + 26] }
    ];
    var borderCol = t.mode === "dark" ? t.gold_hairline : t.ink;
    var out = ['<g id="vedic-north">'];
    out.push('<text x="40" y="34" font-size="14" font-weight="700" fill="' + t.ink + '">' + esc((meta.name || "Chart") + ": " + divTitle) + "</text>");
    out.push('<text x="40" y="52" font-size="10" fill="' + t.muted + '">' + esc(lagnaSub) + "</text>");
    out.push('<text x="580" y="34" text-anchor="end" font-size="10" font-weight="600" fill="' + t.accent + '">North Indian Kundali</text>');
    out.push('<text x="580" y="52" text-anchor="end" font-size="9.5" fill="' + t.muted + '">Ayanamsa: ' + esc(ayanStr) + "</text>");

    polys.forEach(function (poly) {
      var hInfo = houses[poly.house - 1];
      var rashiNum = SIGNS.indexOf(hInfo.sign) + 1;
      var ptsAttr = poly.pts.map(function (pt) { return pt[0].toFixed(1) + "," + pt[1].toFixed(1); }).join(" ");
      var fill = poly.house === 1 ? t.elevated : t.panel;
      var fillOp = poly.house === 1 ? "0.95" : "0.75";
      out.push('<polygon points="' + ptsAttr + '" fill="' + fill + '" fill-opacity="' + fillOp + '" stroke="' + borderCol + '" stroke-width="1.25"/>');
      out.push('<text x="' + poly.rxy[0].toFixed(1) + '" y="' + poly.rxy[1].toFixed(1) + '" text-anchor="middle" dominant-baseline="central" font-size="10.5" font-weight="700" fill="' + t.accent + '">' + rashiNum + "</text>");
      if (poly.house === 1) {
        out.push('<text x="' + xm.toFixed(1) + '" y="' + (y0 + 36).toFixed(1) + '" text-anchor="middle" dominant-baseline="central" font-size="9.5" font-weight="700" letter-spacing="0.6" fill="' + t.accent + '">Lagna</text>');
      }
      var tokens = vedicPlanetTokens(byHouse[poly.house], d1Retro, divisional === "d1");
      if (tokens.length > 0) {
        var bx = poly.bxy[0], by = poly.bxy[1];
        if (tokens.length <= 3) {
          var startY = by - ((tokens.length - 1) * 14.0) / 2.0;
          tokens.forEach(function (tok, idx) {
            var yPos = startY + idx * 14.0 + (poly.house === 1 ? 8.0 : 0.0);
            out.push('<text x="' + bx.toFixed(1) + '" y="' + yPos.toFixed(1) + '" text-anchor="middle" dominant-baseline="central" font-size="10.5" font-weight="600" fill="' + (tok[1] ? t.retrograde : t.ink) + '">' + esc(tok[0]) + "</text>");
          });
        } else {
          var mid = Math.floor((tokens.length + 1) / 2);
          var rows = [tokens.slice(0, mid), tokens.slice(mid)];
          var sy = by - 11.0;
          rows.forEach(function (rToks, rIdx) {
            var rTxt = rToks.map(function (tk) { return tk[0]; }).join("  ");
            var yPos2 = sy + rIdx * 15.0 + (poly.house === 1 ? 8.0 : 0.0);
            var col2 = (rToks.length === 1 && rToks[0][1]) ? t.retrograde : t.ink;
            out.push('<text x="' + bx.toFixed(1) + '" y="' + yPos2.toFixed(1) + '" text-anchor="middle" dominant-baseline="central" font-size="9.2" font-weight="600" fill="' + col2 + '">' + esc(rTxt) + "</text>");
          });
        }
      }
    });
    out.push('<rect x="' + x0 + '" y="' + y0 + '" width="' + s + '" height="' + s + '" fill="none" stroke="' + borderCol + '" stroke-width="2"/>');
    out.push("</g>");
    return out.join("");
  }

  function renderVedicSouthGroup(t, payload, vedic, divisional) {
    var div = vedic[divisional];
    var planets = div.planets;
    var d1Retro = {};
    vedic.d1.planets.forEach(function (p) { d1Retro[p.body] = !!p.retrograde; });
    var bySign = {};
    SIGNS.forEach(function (s) { bySign[s] = []; });
    planets.forEach(function (p) { if (bySign[p.sign]) bySign[p.sign].push(p); });

    var meta = payload.meta || {};
    var ayan = vedic.ayanamsa || {};
    var ayanStr = (ayan.name ? ayan.name.charAt(0).toUpperCase() + ayan.name.slice(1) : "Lahiri") + " " + Number(ayan.value || 0).toFixed(2) + "°";
    var asc = div.ascendant;
    var lagnaSign = asc.sign;
    var divTitle = divisional === "d1" ? "D1 Rashi" : "D9 Navamsa";
    var x0 = 40, y0 = 40, cell = 140;
    var borderCol = t.mode === "dark" ? t.gold_hairline : t.ink;
    var out = ['<g id="vedic-south">'];

    SIGNS.forEach(function (sign) {
      var coord = SOUTH_GRID_COORDS[sign];
      if (!coord) return;
      var cx0 = x0 + coord[0] * cell, cy0 = y0 + coord[1] * cell;
      var isLagna = sign === lagnaSign;
      out.push('<rect x="' + cx0 + '" y="' + cy0 + '" width="' + cell + '" height="' + cell + '" fill="' + (isLagna ? t.elevated : t.panel) + '" stroke="' + borderCol + '" stroke-width="1.3"/>');
      if (isLagna) {
        out.push('<line x1="' + cx0 + '" y1="' + (cy0 + 28) + '" x2="' + (cx0 + 28) + '" y2="' + cy0 + '" stroke="' + t.accent + '" stroke-width="1.6"/>');
        out.push('<line x1="' + cx0 + '" y1="' + (cy0 + 34) + '" x2="' + (cx0 + 34) + '" y2="' + cy0 + '" stroke="' + t.accent + '" stroke-width="1" stroke-opacity="0.75"/>');
        out.push('<text x="' + (cx0 + 34) + '" y="' + (cy0 + 17) + '" font-size="10" font-weight="700" fill="' + t.accent + '">Asc</text>');
      }
      var elemCol = t.elements[SIGN_ELEMENTS[sign]];
      out.push('<text x="' + (cx0 + cell - 8) + '" y="' + (cy0 + 16) + '" text-anchor="end" font-size="10.5" fill="' + elemCol + '">' + esc((SIGN_GLYPHS[sign] || "") + " " + (SIGN_ABBR[sign] || "")) + "</text>");
      var tokens = vedicPlanetTokens(bySign[sign], d1Retro, divisional === "d1");
      tokens.forEach(function (tok, idx) {
        var tx, ty, fs;
        if (tokens.length <= 4) {
          tx = cx0 + cell / 2; ty = cy0 + 44 + idx * 20; fs = "11";
        } else {
          tx = cx0 + (idx % 2 === 0 ? 38 : 102); ty = cy0 + 42 + Math.floor(idx / 2) * 19; fs = "9.8";
        }
        out.push('<text x="' + tx.toFixed(1) + '" y="' + ty.toFixed(1) + '" text-anchor="middle" dominant-baseline="central" font-size="' + fs + '" font-weight="600" fill="' + (tok[1] ? t.retrograde : t.ink) + '">' + esc(tok[0]) + "</text>");
      });
    });

    var sx0 = x0 + cell, sy0 = y0 + cell, sw = cell * 2, scx = sx0 + sw / 2, scy = sy0 + sw / 2;
    out.push('<rect x="' + sx0 + '" y="' + sy0 + '" width="' + sw + '" height="' + sw + '" fill="' + t.wheel_bg + '" stroke="' + borderCol + '" stroke-width="1.6"/>');
    out.push('<text x="' + scx + '" y="' + (scy - 56) + '" text-anchor="middle" font-size="15" font-weight="700" fill="' + t.ink + '">' + esc(meta.name || "Chart") + "</text>");
    out.push('<text x="' + scx + '" y="' + (scy - 32) + '" text-anchor="middle" font-size="12" font-weight="700" fill="' + t.accent + '">' + esc(divTitle) + "</text>");
    out.push('<text x="' + scx + '" y="' + (scy - 12) + '" text-anchor="middle" font-size="10" fill="' + t.muted + '">South Indian Chart</text>');
    var lagLine = "Lagna: " + lagnaSign + (divisional === "d1" && asc.dms ? (" " + asc.dms) : "");
    out.push('<text x="' + scx + '" y="' + (scy + 16) + '" text-anchor="middle" font-size="11" font-weight="600" fill="' + t.ink + '">' + esc(lagLine) + "</text>");
    if (divisional === "d1" && asc.nakshatra) {
      out.push('<text x="' + scx + '" y="' + (scy + 36) + '" text-anchor="middle" font-size="10" fill="' + t.muted + '">' + esc(asc.nakshatra + " (Pada " + (asc.pada || "") + ")") + "</text>");
    }
    out.push('<text x="' + scx + '" y="' + (scy + 60) + '" text-anchor="middle" font-size="10" fill="' + t.muted + '">Ayanamsa: ' + esc(ayanStr) + "</text>");
    if (meta.local_time) {
      out.push('<text x="' + scx + '" y="' + (scy + 80) + '" text-anchor="middle" font-size="8.8" fill="' + t.muted + '">' + esc(meta.local_time) + "</text>");
    }
    out.push('<rect x="' + x0 + '" y="' + y0 + '" width="' + (cell * 4) + '" height="' + (cell * 4) + '" fill="none" stroke="' + borderCol + '" stroke-width="2"/>');
    out.push("</g>");
    return out.join("");
  }

  function renderVedicSvgDom() {
    var t = currentTheme();
    var p = STATE.payload || {};
    var vedic = p.vedic;
    if (!vedic) {
      return (
        '<svg id="stage-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 640">' +
        renderBackdrop(t, 640, false) +
        '<text x="320" y="320" text-anchor="middle" font-size="14" fill="' + t.muted + '">Vedic chart unavailable (heliocentric mode).</text>' +
        "</svg>"
      );
    }
    var inner = STATE.vedicStyle === "north"
      ? renderVedicNorthGroup(t, p, vedic, STATE.vedicDivisional)
      : renderVedicSouthGroup(t, p, vedic, STATE.vedicDivisional);
    return (
      '<svg id="stage-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 640" font-family="DejaVu Sans, Noto Sans, Segoe UI, system-ui, sans-serif">' +
      renderBackdrop(t, 640, false) + inner + "</svg>"
    );
  }

  function applyHighlight() {
    var svg = el("stage-svg");
    if (!svg) return;
    var activeId = STATE.hoveredId || STATE.selectedId;
    var nodes = svg.querySelectorAll(".interactive-node");
    var chords = svg.querySelectorAll(".aspect-chord");
    if (!activeId) {
      nodes.forEach(function (n) { n.classList.remove("dimmed", "selected"); });
      chords.forEach(function (c) { c.classList.remove("dimmed", "highlighted"); });
      return;
    }
    var connected = new Set([activeId]);
    chords.forEach(function (c) {
      var a = c.getAttribute("data-a");
      var b = c.getAttribute("data-b");
      if (a === activeId || b === activeId) {
        c.classList.add("highlighted");
        c.classList.remove("dimmed");
        if (a) connected.add(a);
        if (b) connected.add(b);
      } else {
        c.classList.add("dimmed");
        c.classList.remove("highlighted");
      }
    });
    nodes.forEach(function (n) {
      var nid = n.getAttribute("data-node-id");
      if (nid === activeId) {
        n.classList.add("selected");
        n.classList.remove("dimmed");
      } else if (connected.has(nid)) {
        n.classList.remove("dimmed", "selected");
      } else {
        n.classList.add("dimmed");
        n.classList.remove("selected");
      }
    });
  }

  function bindSvgInteractions() {
    var svg = el("stage-svg");
    if (!svg) return;
    svg.querySelectorAll(".interactive-node").forEach(function (node) {
      var nid = node.getAttribute("data-node-id");
      node.addEventListener("mouseenter", function () {
        STATE.hoveredId = nid;
        applyHighlight();
        renderDetailCard();
      });
      node.addEventListener("mouseleave", function () {
        STATE.hoveredId = null;
        applyHighlight();
        renderDetailCard();
      });
      node.addEventListener("click", function (ev) {
        ev.stopPropagation();
        STATE.selectedId = (STATE.selectedId === nid) ? null : nid;
        applyHighlight();
        renderDetailCard();
        renderRoster();
      });
    });
    svg.addEventListener("click", function () {
      if (STATE.selectedId) {
        STATE.selectedId = null;
        applyHighlight();
        renderDetailCard();
        renderRoster();
      }
    });
    applyHighlight();
  }

  function renderStage() {
    var wrap = el("stage-svg-wrap");
    if (!wrap) return;
    if (STATE.view === "natal") wrap.innerHTML = renderNatalSvgDom();
    else if (STATE.view === "biwheel") wrap.innerHTML = renderBiwheelSvgDom();
    else wrap.innerHTML = renderVedicSvgDom();
    bindSvgInteractions();
  }

  function syncScrubberMode() {
    var card = el("scrubber-card");
    if (card) {
      card.classList.toggle("scrubber-collapsed", STATE.view !== "biwheel");
    }
  }

  function renderHeader() {
    var meta = (STATE.payload && STATE.payload.meta) || {};
    var houses = (STATE.payload && STATE.payload.houses) || {};
    var st = meta.settings || {};
    var summary = [
      meta.name || "Chart",
      meta.local_time || "",
      houses.system_name || houses.system_used || "",
      st.zodiac === "sidereal" ? ("Sidereal (" + (st.ayanamsa || "") + ")") : "Tropical"
    ].filter(Boolean).join(" · ");
    el("summary-pill").textContent = summary;

    document.querySelectorAll("#view-tabs button").forEach(function (btn) {
      btn.classList.toggle("active", btn.getAttribute("data-view") === STATE.view);
    });
    var tBtn = el("btn-theme");
    if (tBtn) {
      tBtn.textContent = STATE.theme === "astrolabe" ? "Theme: Manuscript" : "Theme: Astrolabe";
    }
    syncScrubberMode();
  }

  function renderRoster() {
    var box = el("roster-chips");
    if (!box) return;
    var p = STATE.payload || {};
    var positions = p.positions || {};
    var activeId = STATE.selectedId || "natal:Sun";
    var chips = [];
    Object.keys(positions).forEach(function (name) {
      if (!STATE.showOuter && OUTER_SET.has(name)) return;
      var nid = "natal:" + name;
      var g = PLANET_GLYPHS[name] || "";
      chips.push(
        '<button type="button" class="roster-chip' + (activeId === nid ? " active" : "") + '" data-nid="' + esc(nid) + '">' +
        esc(g + " " + name) + "</button>"
      );
    });
    CARDINAL_ANGLES.forEach(function (key) {
      if (!(p.angles && p.angles[key])) return;
      var nid = "angle:" + key;
      chips.push(
        '<button type="button" class="roster-chip' + (activeId === nid ? " active" : "") + '" data-nid="' + esc(nid) + '">' +
        esc(key) + "</button>"
      );
    });
    box.innerHTML = chips.join("");
    box.querySelectorAll(".roster-chip").forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.selectedId = btn.getAttribute("data-nid");
        applyHighlight();
        renderDetailCard();
        renderRoster();
      });
    });
  }

  function renderDetailCard() {
    var box = el("detail-card");
    if (!box) return;
    var p = STATE.payload || {};
    var positions = p.positions || {};
    var angles = p.angles || {};
    var trad = p.traditional || {};
    var lots = trad.lots || {};
    var activeId = STATE.hoveredId || STATE.selectedId;
    if (!activeId) {
      activeId = positions.Sun ? "natal:Sun" : (Object.keys(positions)[0] ? "natal:" + Object.keys(positions)[0] : "angle:ASC");
    }

    var parts = activeId.split(":");
    var kind = parts[0];
    var name = parts.slice(1).join(":");

    if (kind === "lot" && lots[name]) {
      var lot = lots[name];
      box.innerHTML =
        '<div class="card-h"><span>' + esc((LOT_GLYPHS[name] || "◇") + " Lot of " + name) + '</span><span class="muted" style="font-size:11px;font-weight:600">Hermetic Lot</span></div>' +
        '<div class="kv-grid">' +
        '<div class="kv-item"><span class="kv-k">Position</span><span class="kv-v">' + esc(lot.pos || "") + "</span></div>" +
        '<div class="kv-item"><span class="kv-k">Whole-Sign House</span><span class="kv-v">H' + esc(lot.house) + "</span></div>" +
        '<div class="kv-item"><span class="kv-k">Domicile Lord</span><span class="kv-v">' + esc(lot.lord || "") + "</span></div>" +
        '<div class="kv-item"><span class="kv-k">Longitude</span><span class="kv-v">' + esc(Number(lot.lon).toFixed(4)) + "°</span></div>" +
        "</div>";
      return;
    }

    if (kind === "angle" && angles[name]) {
      var ang = angles[name];
      box.innerHTML =
        '<div class="card-h"><span>' + esc(name) + '</span><span class="muted" style="font-size:11px;font-weight:600">Angle</span></div>' +
        '<div class="kv-grid">' +
        '<div class="kv-item"><span class="kv-k">Sign &amp; Degree</span><span class="kv-v">' + esc(ang.dms + " " + ang.sign) + "</span></div>" +
        '<div class="kv-item"><span class="kv-k">Whole-Sign House</span><span class="kv-v">H' + esc(ang.house_whole_sign) + "</span></div>" +
        '<div class="kv-item"><span class="kv-k">Longitude</span><span class="kv-v">' + esc(Number(ang.lon).toFixed(4)) + "°</span></div>" +
        "</div>";
      return;
    }

    var pos = kind === "transit"
      ? ((STATE.transitPositions && STATE.transitPositions[name]) || (p.transit && p.transit.positions && p.transit.positions[name]))
      : positions[name];

    if (!pos) {
      box.innerHTML = '<div class="muted">Hover or click any planet, angle, or lot on the wheel.</div>';
      return;
    }

    var isTransit = kind === "transit";
    var badgeHtml = "";
    if (isTransit) badgeHtml += '<span class="badge badge-transit">Transit</span> ';
    if (pos.retrograde) badgeHtml += '<span class="badge badge-retro">℞</span> ';

    var html =
      '<div class="card-h"><span>' + esc((PLANET_GLYPHS[name] || "") + " " + name) + "</span><span>" + badgeHtml + "</span></div>" +
      '<div class="kv-grid">' +
      '<div class="kv-item"><span class="kv-k">Sign &amp; Degree</span><span class="kv-v">' + esc((pos.dms || formatDms(pos.lon)) + " " + (pos.sign || "")) + "</span></div>" +
      '<div class="kv-item"><span class="kv-k">Longitude</span><span class="kv-v">' + esc(Number(pos.lon).toFixed(4)) + "°</span></div>" +
      (isTransit
        ? '<div class="kv-item"><span class="kv-k">Natal House</span><span class="kv-v">H' + esc(pos.natal_house || "-") + "</span></div>"
        : '<div class="kv-item"><span class="kv-k">Houses (WS / Quad)</span><span class="kv-v">H' + esc(pos.house_whole_sign) + " / H" + esc(pos.house_quadrant) + "</span></div>") +
      '<div class="kv-item"><span class="kv-k">Speed</span><span class="kv-v">' + esc(pos.speed != null ? Number(pos.speed).toFixed(4) + "°/d" : "-") + "</span></div>" +
      '<div class="kv-item"><span class="kv-k">Declination</span><span class="kv-v">' + esc(pos.dec != null ? Number(pos.dec).toFixed(2) + "°" : "-") + "</span></div>" +
      '<div class="kv-item"><span class="kv-k">Latitude</span><span class="kv-v">' + esc(pos.lat != null ? Number(pos.lat).toFixed(2) + "°" : "-") + "</span></div>" +
      "</div>";

    if (!isTransit && trad) {
      var dig = trad.dignities && trad.dignities[name];
      if (dig) {
        var trip = dig.triplicity_lords ? [dig.triplicity_lords.day, dig.triplicity_lords.night, dig.triplicity_lords.participating].filter(Boolean).join("/") : "-";
        var digSummary = [];
        if (dig.dignities && dig.dignities.length) digSummary.push("Dignities: " + dig.dignities.join(", "));
        if (dig.debilities && dig.debilities.length) digSummary.push("Debilities: " + dig.debilities.join(", "));
        if (dig.peregrine) digSummary.push("Peregrine");
        html += '<div style="margin-top:8px;padding-top:7px;border-top:1px solid var(--border)">' +
          '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:5px">' +
          '<strong style="font-size:11px;color:var(--accent)">Essential Dignity</strong>' +
          '<span class="mono" style="font-size:11px;color:var(--accent);font-weight:600">Lilly: ' + esc(dig.lilly_score) + "</span></div>" +
          (digSummary.length ? ('<div style="font-size:11.5px;margin-bottom:6px">' + esc(digSummary.join(" · ")) + "</div>") : "") +
          '<div class="kv-grid">' +
          '<div class="kv-item"><span class="kv-k">Domicile / Exalt</span><span class="kv-v">' + esc((dig.domicile_lord || "-") + " / " + (dig.exaltation_lord || "-")) + "</span></div>" +
          '<div class="kv-item"><span class="kv-k">Bound / Face</span><span class="kv-v">' + esc((dig.bound_lord || "-") + " / " + (dig.face_lord || "-")) + "</span></div>" +
          '<div class="kv-item" style="grid-column:1/-1"><span class="kv-k">Triplicity (D/N/P)</span><span class="kv-v">' + esc(trip) + "</span></div>" +
          "</div></div>";
      }

      var sectP = trad.sect && trad.sect.planets && trad.sect.planets[name];
      var sp = trad.solar_phase && trad.solar_phase[name];
      if (sectP || sp) {
        var metaNotes = [];
        var solarBadges = [];
        if (sectP) {
          var sectParts = [sectP.sect];
          if (sectP.of_chart_sect) sectParts.push("of sect");
          if (sectP.halb) sectParts.push("halb");
          if (sectP.hayz) sectParts.push("hayz");
          metaNotes.push("Sect: " + sectParts.join(", "));
        }
        if (sp) {
          var spState = String(sp.state || "");
          if (spState === "cazimi") {
            solarBadges.push('<span class="badge badge-accent">Cazimi</span>');
          } else if (spState === "combust") {
            solarBadges.push('<span class="badge badge-warn">Combust</span>');
          }
          var spParts = [spState + " (" + sp.elongation + "°)"];
          if (sp.oriental === true) spParts.push("oriental");
          else if (sp.oriental === false) spParts.push("occidental");
          if (sp.moon_phase) spParts.push(sp.moon_phase);
          metaNotes.push("Solar: " + spParts.join(", "));
        }
        html += '<div style="margin-top:7px;font-size:11.5px;display:flex;flex-wrap:wrap;align-items:center;gap:6px">' +
          solarBadges.join("") +
          '<span class="muted">' + esc(metaNotes.join(" · ")) + "</span></div>";
      }

      var relRec = (trad.receptions || []).filter(function (r) {
        return r.a === name || r.b === name || r.receiver === name || r.received === name;
      });
      if (relRec.length) {
        html += '<div style="margin-top:7px;font-size:11.5px"><span class="muted">Receptions:</span> ' +
          relRec.map(function (r) {
            return r.type === "mutual"
              ? (r.a + " ↔ " + r.b + " (" + (r.by || []).join(", ") + ")")
              : (r.receiver + " receives " + r.received + " (" + (r.by || []).join(", ") + ")");
          }).map(esc).join(" · ") + "</div>";
      }

      var test = trad.testimonies && trad.testimonies[name];
      if (test && ((test.bonification && test.bonification.length) || (test.maltreatment && test.maltreatment.length))) {
        html += '<div style="margin-top:5px;font-size:11.5px">';
        if (test.bonification && test.bonification.length) {
          html += '<div><span style="color:var(--asp-trine);font-weight:600">Bonification:</span> ' + esc(test.bonification.join(", ")) + "</div>";
        }
        if (test.maltreatment && test.maltreatment.length) {
          html += '<div style="margin-top:3px"><span style="color:var(--asp-square);font-weight:600">Maltreatment:</span> ' + esc(test.maltreatment.join(", ")) + "</div>";
        }
        html += "</div>";
      }

      var aspKey = ASPECT_MODE_KEYS[STATE.aspectMode] || "aspects_degree_moiety";
      var asps = (trad[aspKey] || []).filter(function (a) { return a.a === name || a.b === name; });
      if (asps.length) {
        html += '<div style="margin-top:8px;padding-top:7px;border-top:1px solid var(--border)">' +
          '<strong style="font-size:11px;color:var(--accent)">Active Aspects (' + esc(STATE.aspectMode) + ")</strong>" +
          '<table class="mini"><tbody>' +
          asps.slice(0, 12).map(function (a) {
            var other = a.a === name ? a.b : a.a;
            return "<tr><td>" + esc((ASPECT_GLYPHS[a.kind] || "") + " " + a.kind + " " + other) +
              '</td><td class="mono" style="text-align:right">' + esc(a.orb + "°") +
              (a.applying ? " app" : " sep") + "</td></tr>";
          }).join("") +
          "</tbody></table></div>";
      }
    }

    box.innerHTML = html;
  }

  function renderTransitAspectsTable() {
    var box = el("transit-aspects-card");
    if (!box) return;
    var asps = (STATE.transitAspects || (STATE.payload.transit && STATE.payload.transit.aspects) || []).filter(function (a) {
      return STATE.showOuter || (!OUTER_SET.has(a.transit) && !OUTER_SET.has(a.natal));
    });
    var iso = STATE.transitIso || (STATE.payload.transit && STATE.payload.transit.iso) || "";
    var head = '<div class="card-h"><span>Transit-to-Natal Aspects</span><span class="muted mono" style="font-size:10.5px">' + esc(iso.slice(0, 16)) + "</span></div>";
    if (!asps.length) {
      box.innerHTML = head + '<div class="muted">No tight transit-to-natal aspects at this instant.</div>';
      return;
    }
    var rows = asps.slice(0, 20).map(function (a) {
      var col = "var(--asp-" + a.aspect + ")";
      return '<tr class="clickable" data-tid="transit:' + esc(a.transit) + '">' +
        '<td><span style="color:var(--transit)">' + esc(a.transit) + "</span></td>" +
        '<td style="color:' + col + '">' + esc((ASPECT_GLYPHS[a.aspect] || "") + " " + a.aspect) + "</td>" +
        "<td>" + esc(a.natal) + "</td>" +
        '<td class="mono">' + esc(Number(a.orb).toFixed(2) + "°") + "</td>" +
        "<td>" + esc(a.applying ? "app" : "sep") + "</td></tr>";
    }).join("");
    box.innerHTML = head + '<table class="mini"><thead><tr><th>Tr</th><th>Aspect</th><th>Na</th><th>Orb</th><th>State</th></tr></thead><tbody>' + rows + "</tbody></table>";
    box.querySelectorAll("tr.clickable").forEach(function (tr) {
      tr.addEventListener("click", function () {
        STATE.selectedId = tr.getAttribute("data-tid");
        applyHighlight();
        renderDetailCard();
      });
    });
  }

  function renderHellenisticTab() {
    var box = el("tab-hellenistic");
    if (!box) return;
    var trad = STATE.payload && STATE.payload.traditional;
    if (!trad) {
      box.innerHTML = '<div class="card muted">Traditional &amp; Hellenistic doctrine is disabled in heliocentric mode.</div>';
      return;
    }
    var sect = trad.sect || {};
    var sectHtml =
      '<div class="card"><div class="card-h"><span>Chart Sect</span><span class="mono" style="font-size:11px;color:var(--accent)">' + esc(String(sect.chart || "").toUpperCase()) + " CHART</span></div>" +
      '<div class="kv-grid">' +
      '<div class="kv-item"><span class="kv-k">Sect Light</span><span class="kv-v">' + esc(sect.sect_light) + "</span></div>" +
      '<div class="kv-item"><span class="kv-k">Mercury Sect</span><span class="kv-v">' + esc(sect.mercury_sect) + "</span></div>" +
      '<div class="kv-item"><span class="kv-k">Benefic (Sect / Ctry)</span><span class="kv-v">' + esc(sect.benefic_of_sect + " / " + sect.benefic_contrary) + "</span></div>" +
      '<div class="kv-item"><span class="kv-k">Malefic (Sect / Ctry)</span><span class="kv-v">' + esc(sect.malefic_of_sect + " / " + sect.malefic_contrary) + "</span></div>" +
      "</div></div>";

    var lots = trad.lots || {};
    var lotRows = Object.keys(lots).map(function (k) {
      var l = lots[k];
      return '<tr class="clickable" data-lot="lot:' + esc(k) + '">' +
        "<td>" + esc((LOT_GLYPHS[k] || "◇") + " " + k) + "</td>" +
        '<td class="mono">' + esc(l.pos) + "</td>" +
        "<td>H" + esc(l.house) + "</td>" +
        "<td>" + esc(l.lord) + "</td></tr>";
    }).join("");
    var lotsHtml =
      '<div class="card"><div class="card-h"><span>7 Hermetic Lots</span><span class="muted">click to highlight</span></div>' +
      '<table class="mini"><thead><tr><th>Lot</th><th>Position</th><th>House</th><th>Lord</th></tr></thead><tbody>' + lotRows + "</tbody></table></div>";

    var tl = trad.time_lords || {};
    var prof = tl.profection || {};
    var profHtml =
      '<div class="card"><div class="card-h"><span>Annual &amp; Monthly Profections</span><span class="mono" style="font-size:11px;color:var(--accent)">Age ' + esc(prof.age) + "</span></div>" +
      '<div class="kv-grid">' +
      '<div class="kv-item"><span class="kv-k">Year House / Sign</span><span class="kv-v">H' + esc(prof.year_house) + " " + esc(prof.year_sign) + "</span></div>" +
      '<div class="kv-item"><span class="kv-k">Lord of the Year</span><span class="kv-v">' + esc(prof.lord_of_year) + " (H" + esc(prof.lord_of_year_natal_house) + ")</span></div>" +
      '<div class="kv-item"><span class="kv-k">Month Sign / Lord</span><span class="kv-v">' + esc(prof.month_sign + " · " + prof.lord_of_month) + "</span></div>" +
      '<div class="kv-item"><span class="kv-k">Year Span</span><span class="kv-v">' + esc(prof.year_runs) + "</span></div>" +
      "</div></div>";

    var zr = tl.zodiacal_releasing || {};
    var zrCards = ["Fortune", "Spirit"].map(function (lotKey) {
      var data = zr[lotKey];
      if (!data) return "";
      var lvls = (data.levels || []).map(function (lv) {
        var badges = [];
        if (lv.peak) badges.push('<span class="badge badge-accent">Peak</span>');
        if (lv.angular_to_lot) badges.push('<span class="badge badge-good">Angular</span>');
        if (lv.loosing_of_bond) badges.push('<span class="badge badge-warn" title="Loosing of Bond">LB</span>');
        return '<div class="zr-card">' +
          '<div style="display:flex;justify-content:space-between;align-items:center"><strong>' + esc(lv.level + " · " + lv.sign) + '</strong><span class="muted">' + esc(lv.ruler) + "</span></div>" +
          '<div class="mono muted" style="font-size:10.5px;margin:2px 0">' + esc(lv.start + " → " + lv.end) + "</div>" +
          (badges.length ? ('<div style="display:flex;flex-wrap:wrap;gap:3px;margin-top:3px">' + badges.join("") + "</div>") : "") +
          "</div>";
      }).join("");
      return '<div><div style="font-size:11px;font-weight:700;margin-bottom:4px">' + esc("Lot of " + lotKey + " (" + data.lot_sign + ")") + '</div><div class="zr-levels">' + lvls + "</div></div>";
    }).join("");
    var zrHtml = '<div class="card"><div class="card-h"><span>Zodiacal Releasing (L1–L4)</span></div><div class="zr-grid">' + zrCards + "</div></div>";

    var fird = tl.firdaria || {};
    var curF = (fird.current || []).map(function (c) {
      return c.level === 1
        ? ("Major: " + c.ruler + " (" + c.start + " → " + c.end + ")")
        : ("Sub: " + c.ruler + "/" + c.sub_ruler + " (" + c.start + " → " + c.end + ")");
    }).join(" · ");
    var majors = fird.majors || [];
    var totalYears = majors.reduce(function (acc, m) { return acc + (Number(m.years) || 1); }, 0) || 1;
    var segs = majors.map(function (m) {
      var w = ((Number(m.years) || 1) / totalYears) * 100;
      return '<div class="firdaria-seg' + (m.active ? " active" : "") + '" style="width:' + w.toFixed(2) + '%" title="' + esc(m.ruler + ": " + m.start + " → " + m.end + " (" + m.years + "y)") + '">' +
        esc(m.ruler === "North Node" ? "NN" : (m.ruler === "South Node" ? "SN" : m.ruler.slice(0, 2))) + "</div>";
    }).join("");
    var firdHtml =
      '<div class="card"><div class="card-h"><span>Firdaria</span><span class="muted">' + esc(fird.preset || "") + "</span></div>" +
      '<div style="font-size:11.5px;margin-bottom:4px">' + esc(curF) + "</div>" +
      '<div class="firdaria-bar">' + segs + "</div></div>";

    var disp = trad.dispositors || {};
    var recList = (trad.receptions || []).map(function (r) {
      return r.type === "mutual"
        ? (r.a + " ↔ " + r.b + " [" + (r.by || []).join(", ") + "]" + (r.in_aspect ? " (" + r.in_aspect + ")" : ""))
        : (r.receiver + " → " + r.received + " [" + (r.by || []).join(", ") + "]" + (r.in_aspect ? " (" + r.in_aspect + ")" : ""));
    });
    var dispHtml =
      '<div class="card"><div class="card-h"><span>Receptions &amp; Dispositors</span></div>' +
      '<div style="font-size:11.5px;margin-bottom:4px"><span class="muted">Final Dispositors:</span> ' + esc((disp.final_dispositors || []).join(", ") || "None") + "</div>" +
      '<div style="font-size:11.5px;margin-bottom:6px"><span class="muted">Mutual Loops:</span> ' + esc((disp.mutual_loops || []).map(function (l) { return l.join(" → "); }).join(" | ") || "None") + "</div>" +
      (recList.length ? ('<ul style="margin:0;padding-left:16px;font-size:11.5px">' + recList.map(function (s) { return "<li>" + esc(s) + "</li>"; }).join("") + "</ul>") : '<div class="muted">No receptions</div>') +
      "</div>";

    var stars = trad.fixed_stars || [];
    var starsHtml =
      '<div class="card"><div class="card-h"><span>Fixed Star Contacts</span><span class="muted mono" style="font-size:11px">' + stars.length + "</span></div>" +
      (stars.length
        ? ('<table class="mini"><thead><tr><th>Star</th><th>Point</th><th>Contact</th><th>Orb</th></tr></thead><tbody>' +
           stars.slice(0, 20).map(function (st) {
             return "<tr><td>" + esc(st.star) + "</td><td>" + esc(st.point) + "</td><td>" + esc(st.contact) + '</td><td class="mono">' + esc(st.orb + "°") + "</td></tr>";
           }).join("") + "</tbody></table>")
        : '<div class="muted">No tight fixed star contacts.</div>') +
      "</div>";

    box.innerHTML = sectHtml + lotsHtml + profHtml + zrHtml + firdHtml + dispHtml + starsHtml;
    box.querySelectorAll("tr[data-lot]").forEach(function (tr) {
      tr.addEventListener("click", function () {
        STATE.selectedId = tr.getAttribute("data-lot");
        applyHighlight();
        renderDetailCard();
      });
    });
  }

  function renderVedicTab() {
    var box = el("tab-vedic");
    if (!box) return;
    var vedic = STATE.payload && STATE.payload.vedic;
    if (!vedic) {
      box.innerHTML = '<div class="card muted">Vedic chart data is unavailable in this mode.</div>';
      return;
    }

    var ctrlHtml =
      '<div class="card"><div class="toolbar-row" style="justify-content:space-between">' +
      '<div class="segmented" id="vedic-style-seg">' +
      '<button type="button" data-vs="north" class="' + (STATE.vedicStyle === "north" ? "active" : "") + '">North Indian</button>' +
      '<button type="button" data-vs="south" class="' + (STATE.vedicStyle === "south" ? "active" : "") + '">South Indian</button>' +
      "</div>" +
      '<div class="segmented" id="vedic-div-seg">' +
      '<button type="button" data-vd="d1" class="' + (STATE.vedicDivisional === "d1" ? "active" : "") + '">D1 Rashi</button>' +
      '<button type="button" data-vd="d9" class="' + (STATE.vedicDivisional === "d9" ? "active" : "") + '">D9 Navamsa</button>' +
      "</div></div></div>";

    var pan = vedic.panchanga || {};
    var ayan = vedic.ayanamsa || {};
    var panHtml =
      '<div class="card"><div class="card-h"><span>Panchanga</span><span class="muted">' + esc((ayan.name || "") + " " + Number(ayan.value || 0).toFixed(2) + "°") + "</span></div>" +
      '<div class="kv-grid">' +
      '<div class="kv-item"><span class="kv-k">Tithi</span><span class="kv-v">' + esc(pan.tithi) + "</span></div>" +
      '<div class="kv-item"><span class="kv-k">Nakshatra</span><span class="kv-v">' + esc(pan.nakshatra) + "</span></div>" +
      '<div class="kv-item"><span class="kv-k">Yoga</span><span class="kv-v">' + esc(pan.yoga) + "</span></div>" +
      '<div class="kv-item"><span class="kv-k">Karana / Vaara</span><span class="kv-v">' + esc(pan.karana + " / " + pan.vaara) + "</span></div>" +
      "</div></div>";

    var grahaRows = (vedic.d1 && vedic.d1.planets || []).map(function (g) {
      var sh = g.shadbala && g.shadbala.Shadbala;
      var rupas = sh ? (Number(sh.Rupas).toFixed(2) + (sh.MeetsRequirement === "Yes" ? " ✓" : " ✗")) : "-";
      return "<tr><td>" + esc(g.body + (g.retrograde ? " (R)" : "")) + "</td>" +
        "<td>" + esc((SIGN_ABBR[g.sign] || g.sign) + " " + (g.dms || "")) + "</td>" +
        "<td>" + esc((g.nakshatra || "") + " P" + (g.pada || "")) + "</td>" +
        "<td>" + esc(g.dignity || "") + "</td>" +
        '<td class="mono">' + esc(rupas) + "</td></tr>";
    }).join("");
    var grahaHtml =
      '<div class="card"><div class="card-h"><span>Grahas &amp; Shadbala</span></div>' +
      '<table class="mini"><thead><tr><th>Graha</th><th>Sign / Deg</th><th>Nakshatra</th><th>Dignity</th><th>Rupas</th></tr></thead><tbody>' + grahaRows + "</tbody></table></div>";

    var sav = (vedic.ashtakavarga && vedic.ashtakavarga.sav) || {};
    var savCells = SIGNS.map(function (sign) {
      var v = Number(sav[sign] || 0);
      var cls = v >= 30 ? " high" : (v <= 24 ? " low" : "");
      return '<div class="sav-cell' + cls + '"><div class="muted" style="font-size:10px">' + esc(SIGN_ABBR[sign]) + '</div><div class="mono" style="font-weight:700">' + esc(v) + "</div></div>";
    }).join("");
    var savHtml = '<div class="card"><div class="card-h"><span>Sarvashtakavarga (SAV)</span></div><div class="sav-strip">' + savCells + "</div></div>";

    var dashas = vedic.dashas || {};
    var curText = "-";
    if (dashas.current && dashas.current.mahadashas) {
      var mdK = Object.keys(dashas.current.mahadashas)[0];
      if (mdK) {
        var mdObj = dashas.current.mahadashas[mdK];
        var adK = mdObj.antardashas ? Object.keys(mdObj.antardashas)[0] : null;
        var pdK = (adK && mdObj.antardashas[adK].pratyantardashas) ? Object.keys(mdObj.antardashas[adK].pratyantardashas)[0] : null;
        curText = [mdK, adK, pdK].filter(Boolean).join(" / ");
      }
    }
    var mdNodes = (dashas.mahadashas || []).map(function (md) {
      var ads = (md.antardashas || []).map(function (ad) {
        var pds = (ad.pratyantardashas || []).map(function (pd) {
          return '<div style="display:flex;justify-content:space-between;font-size:10.5px;padding:1px 0" class="' + (pd.active ? "dasha-active" : "muted") + '"><span>' + esc(pd.lord) + '</span><span class="mono">' + esc(pd.start + " → " + pd.end) + "</span></div>";
        }).join("");
        return '<div class="dasha-node' + (ad.active ? " open" : "") + '">' +
          '<div class="dasha-head' + (ad.active ? " active" : "") + '"><span>' + esc(md.lord + " / " + ad.lord) + '</span><span class="mono muted">' + esc(ad.start + " → " + ad.end) + "</span></div>" +
          '<div class="dasha-children">' + pds + "</div></div>";
      }).join("");
      return '<div class="dasha-node' + (md.active ? " open" : "") + '">' +
        '<div class="dasha-head' + (md.active ? " active" : "") + '"><span>' + esc(md.lord + " Mahadasha") + '</span><span class="mono muted">' + esc(md.start + " → " + md.end) + "</span></div>" +
        '<div class="dasha-children">' + ads + "</div></div>";
    }).join("");
    var dashaHtml =
      '<div class="card"><div class="card-h"><span>Vimshottari Dashas</span><span class="mono" style="font-size:11px;color:var(--accent)">' + esc(curText) + "</span></div>" +
      mdNodes + "</div>";

    box.innerHTML = ctrlHtml + panHtml + grahaHtml + savHtml + dashaHtml;

    box.querySelectorAll("#vedic-style-seg button").forEach(function (b) {
      b.addEventListener("click", function () {
        STATE.vedicStyle = b.getAttribute("data-vs");
        STATE.view = "vedic";
        renderHeader();
        renderStage();
        renderVedicTab();
      });
    });
    box.querySelectorAll("#vedic-div-seg button").forEach(function (b) {
      b.addEventListener("click", function () {
        STATE.vedicDivisional = b.getAttribute("data-vd");
        STATE.view = "vedic";
        renderHeader();
        renderStage();
        renderVedicTab();
      });
    });
    box.querySelectorAll(".dasha-head").forEach(function (hd) {
      hd.addEventListener("click", function () {
        hd.parentElement.classList.toggle("open");
      });
    });
  }

  function interpSeries(frames, targetMs) {
    if (!frames || frames.length === 0) return null;
    if (targetMs <= frames[0].epoch_ms) return frames[0];
    if (targetMs >= frames[frames.length - 1].epoch_ms) return frames[frames.length - 1];
    var lo = 0, hi = frames.length - 1;
    while (lo + 1 < hi) {
      var mid = (lo + hi) >> 1;
      if (frames[mid].epoch_ms <= targetMs) lo = mid;
      else hi = mid;
    }
    var f0 = frames[lo], f1 = frames[hi];
    var span = f1.epoch_ms - f0.epoch_ms;
    var u = span > 0 ? (targetMs - f0.epoch_ms) / span : 0;
    var planets = {};
    Object.keys(f0.planets).forEach(function (body) {
      var p0 = f0.planets[body];
      var p1 = f1.planets[body];
      if (!p1) { planets[body] = p0; return; }
      var dLon = ((p1.lon - p0.lon + 540) % 360) - 180;
      var lon = norm360(p0.lon + u * dLon);
      var speed = p0.speed + u * (p1.speed - p0.speed);
      planets[body] = { lon: lon, speed: speed };
    });
    return { epoch_ms: targetMs, planets: planets };
  }

  function computeOfflineTransit(targetMs) {
    var kf = (STATE.payload.transit && STATE.payload.transit.keyframes) || {};
    var hourly = kf.hourly || [];
    var daily = kf.daily || [];
    var frame = null;
    if (hourly.length && targetMs >= hourly[0].epoch_ms && targetMs <= hourly[hourly.length - 1].epoch_ms) {
      frame = interpSeries(hourly, targetMs);
    } else if (daily.length) {
      frame = interpSeries(daily, targetMs);
    }
    if (!frame) return;

    var clampedMs = frame.epoch_ms;
    var dt = new Date(clampedMs);
    STATE.transitEpochMs = clampedMs;
    STATE.transitIso = dt.toISOString().slice(0, 19) + "Z";

    var nPos = STATE.payload.positions || {};
    var nAng = STATE.payload.angles || {};
    var posOut = {};
    Object.keys(frame.planets).forEach(function (name) {
      var pl = frame.planets[name];
      var sIdx = signOf(pl.lon);
      posOut[name] = {
        lon: Number(pl.lon.toFixed(4)),
        speed: Number(pl.speed.toFixed(4)),
        sign: SIGNS[sIdx],
        degree: Number((pl.lon % 30).toFixed(4)),
        dms: formatDms(pl.lon),
        retrograde: pl.speed < 0
      };
    });

    var targets = {};
    Object.keys(nPos).forEach(function (k) {
      if (k !== "South Node" && k !== "Lilith") targets[k] = Number(nPos[k].lon);
    });
    if (nAng.ASC) targets.ASC = Number(nAng.ASC.lon);
    if (nAng.MC) targets.MC = Number(nAng.MC.lon);

    var asps = [];
    Object.keys(posOut).forEach(function (tName) {
      var tObj = posOut[tName];
      Object.keys(targets).forEach(function (nName) {
        var nLon = targets[nName];
        var dist = sepDeg(tObj.lon, nLon);
        var maxOrb = (tName === "Sun" || tName === "Moon" || nName === "Sun" || nName === "Moon" || nName === "ASC" || nName === "MC") ? 4.0 : 3.0;
        ASPECT_ANGLES.forEach(function (pair) {
          var aspName = pair[0], ang = pair[1];
          var orb = Math.abs(dist - ang);
          if (orb <= maxOrb) {
            var later = Math.abs(sepDeg(tObj.lon + tObj.speed * 0.01, nLon) - ang);
            asps.push({
              transit: tName,
              natal: nName,
              aspect: aspName,
              angle: ang,
              orb: Number(orb.toFixed(2)),
              applying: later < orb,
              transit_lon: tObj.lon,
              natal_lon: nLon
            });
          }
        });
      });
    });
    asps.sort(function (a, b) { return a.orb - b.orb; });
    STATE.transitPositions = posOut;
    STATE.transitAspects = asps;
  }

  function doServerTransitFetch(iso, reqId) {
    STATE.lastServerFetchMs = performance.now();
    fetch("/api/transit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transit_iso: iso, include_outer: true })
    })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok || reqId !== STATE.transitReqSeq) return;
        STATE.transitEpochMs = res.data.epoch_ms;
        STATE.transitIso = res.data.iso;
        STATE.transitPositions = res.data.positions;
        STATE.transitAspects = res.data.aspects;
        syncScrubberInputs();
        if (STATE.view === "biwheel") renderStage();
        renderTransitAspectsTable();
      })
      .catch(function () {});
  }

  function fetchServerTransit(targetMs) {
    STATE.transitEpochMs = targetMs;
    var iso = new Date(targetMs).toISOString();
    STATE.transitIso = iso;
    if (STATE.playing) {
      syncScrubberInputs();
      if (performance.now() - STATE.lastServerFetchMs >= 160) {
        var reqIdPlay = ++STATE.transitReqSeq;
        doServerTransitFetch(iso, reqIdPlay);
      }
      return;
    }
    var reqId = ++STATE.transitReqSeq;
    clearTimeout(STATE.transitTimer);
    STATE.transitTimer = setTimeout(function () {
      doServerTransitFetch(iso, reqId);
    }, 45);
  }

  function setTransitEpoch(targetMs) {
    if (STATE.serverMode) {
      fetchServerTransit(targetMs);
    } else {
      computeOfflineTransit(targetMs);
      syncScrubberInputs();
      if (STATE.view === "biwheel") renderStage();
      renderTransitAspectsTable();
    }
  }

  function syncScrubberInputs() {
    var slider = el("transit-slider");
    var dtInput = el("transit-datetime");
    var label = el("transit-label");
    var ms = STATE.transitEpochMs || (STATE.payload.transit && STATE.payload.transit.epoch_ms) || Date.now();
    if (slider) {
      if (STATE.serverMode) {
        var base = Number(slider.dataset.centerMs || ms);
        var min = base - 180 * 86400000;
        var max = base + 180 * 86400000;
        if (ms < min || ms > max) {
          slider.dataset.centerMs = String(ms);
          slider.min = String(ms - 180 * 86400000);
          slider.max = String(ms + 180 * 86400000);
        }
        slider.value = String(ms);
      } else {
        var daily = (STATE.payload.transit && STATE.payload.transit.keyframes && STATE.payload.transit.keyframes.daily) || [];
        if (daily.length) {
          slider.min = String(daily[0].epoch_ms);
          slider.max = String(daily[daily.length - 1].epoch_ms);
        }
        slider.value = String(ms);
      }
    }
    if (dtInput) {
      var d = new Date(ms);
      var localIso = new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
      dtInput.value = localIso;
    }
    if (label) {
      label.textContent = STATE.transitIso || new Date(ms).toISOString();
    }
  }

  function stepPlay(ts) {
    if (!STATE.playing) return;
    if (!STATE.lastFrameTs) STATE.lastFrameTs = ts;
    var dtSec = Math.min((ts - STATE.lastFrameTs) / 1000.0, 0.2);
    STATE.lastFrameTs = ts;
    var nextMs = (STATE.transitEpochMs || Date.now()) + dtSec * STATE.speedSecPerSec * 1000.0;
    if (!STATE.serverMode) {
      var daily = (STATE.payload.transit && STATE.payload.transit.keyframes && STATE.payload.transit.keyframes.daily) || [];
      if (daily.length) {
        if (nextMs > daily[daily.length - 1].epoch_ms) nextMs = daily[0].epoch_ms;
        if (nextMs < daily[0].epoch_ms) nextMs = daily[daily.length - 1].epoch_ms;
      }
    }
    setTransitEpoch(nextMs);
    STATE.rafId = requestAnimationFrame(stepPlay);
  }

  function togglePlay() {
    STATE.playing = !STATE.playing;
    var btn = el("btn-play");
    if (btn) btn.textContent = STATE.playing ? "Pause" : "Play";
    if (STATE.playing) {
      if (STATE.view !== "biwheel") {
        STATE.view = "biwheel";
        renderHeader();
        renderStage();
      }
      STATE.lastFrameTs = 0;
      STATE.rafId = requestAnimationFrame(stepPlay);
    } else if (STATE.rafId) {
      cancelAnimationFrame(STATE.rafId);
      STATE.rafId = null;
    }
  }

  function exportSvg() {
    var nameSlug = ((STATE.payload.meta && STATE.payload.meta.name) || "chart").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "chart";
    var viewName = STATE.view === "vedic" ? ("vedic_" + STATE.vedicStyle) : STATE.view;
    var filename = nameSlug + "-" + viewName + ".svg";

    if (STATE.serverMode) {
      fetch("/api/svg", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          view: viewName,
          divisional: STATE.vedicDivisional,
          theme: STATE.theme,
          aspect_mode: STATE.aspectMode,
          show_outer: STATE.showOuter,
          show_lots: STATE.showLots,
          transit_iso: STATE.transitIso || null
        })
      })
        .then(function (r) { return r.text(); })
        .then(function (svgText) { downloadBlob(svgText, filename, "image/svg+xml;charset=utf-8"); });
      return;
    }

    var svg = el("stage-svg");
    if (!svg) return;
    var clone = svg.cloneNode(true);
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    var xml = '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(clone);
    downloadBlob(xml, filename, "image/svg+xml;charset=utf-8");
  }

  function downloadBlob(text, filename, mime) {
    var blob = new Blob([text], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function populateDrawer() {
    if (!STATE.serverMode) return;
    var meta = STATE.payload.meta || {};
    var st = meta.settings || {};
    var opts = STATE.payload.options || {};

    var houseSel = el("f-house");
    if (houseSel && houseSel.options.length === 0) {
      var hs = opts.house_systems || {};
      Object.keys(hs).forEach(function (code) {
        var o = document.createElement("option");
        o.value = code;
        o.textContent = code + ": " + hs[code];
        houseSel.appendChild(o);
      });
    }
    var ayanSel = el("f-ayanamsa");
    if (ayanSel && ayanSel.options.length === 0) {
      (opts.ayanamsas || []).forEach(function (a) {
        var o = document.createElement("option");
        o.value = a;
        o.textContent = a;
        ayanSel.appendChild(o);
      });
    }

    var lt = String(meta.local_time || "");
    el("f-name").value = meta.name || "";
    el("f-date").value = lt.slice(0, 10) || "1990-07-15";
    el("f-time").value = lt.slice(11, 19) || "10:30:00";
    el("f-tz").value = meta.tz || "UTC";
    el("f-lat").value = meta.lat != null ? meta.lat : 41.0082;
    el("f-lon").value = meta.lon != null ? meta.lon : 28.9784;
    if (houseSel) houseSel.value = st.house_system || "P";
    el("f-polar").value = st.polar_fallback || "";
    el("f-zodiac").value = st.zodiac || "tropical";
    if (ayanSel) ayanSel.value = st.ayanamsa || "LAHIRI";
    el("f-perspective").value = st.perspective || "geocentric";
    el("f-node").value = st.node || "true";
    el("f-lilith").value = st.lilith || "mean";
  }

  function submitChartForm(ev) {
    ev.preventDefault();
    var errBox = el("drawer-error");
    errBox.classList.remove("visible");
    errBox.textContent = "";

    var body = {
      name: el("f-name").value,
      date: el("f-date").value,
      time: el("f-time").value,
      tz: el("f-tz").value,
      lat: Number(el("f-lat").value),
      lon: Number(el("f-lon").value),
      house_system: el("f-house").value,
      polar_fallback: el("f-polar").value || null,
      zodiac: el("f-zodiac").value,
      ayanamsa: el("f-ayanamsa").value,
      perspective: el("f-perspective").value,
      node: el("f-node").value,
      lilith: el("f-lilith").value,
      transit_iso: STATE.transitIso || null
    };

    fetch("/api/chart", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok) {
          errBox.textContent = res.data.error || "Failed to calculate chart";
          errBox.classList.add("visible");
          return;
        }
        STATE.payload = res.data;
        if (res.data.transit) {
          STATE.transitEpochMs = res.data.transit.epoch_ms;
          STATE.transitIso = res.data.transit.iso;
          STATE.transitPositions = res.data.transit.positions;
          STATE.transitAspects = res.data.transit.aspects;
        }
        refreshAll();
      })
      .catch(function (err) {
        errBox.textContent = String(err);
        errBox.classList.add("visible");
      });
  }

  function refreshAll() {
    renderHeader();
    renderStage();
    renderRoster();
    renderDetailCard();
    renderTransitAspectsTable();
    renderHellenisticTab();
    renderVedicTab();
    syncScrubberInputs();
  }

  function init() {
    document.documentElement.setAttribute("data-theme", STATE.theme);
    if (STATE.payload.transit) {
      STATE.transitEpochMs = STATE.payload.transit.epoch_ms;
      STATE.transitIso = STATE.payload.transit.iso;
      STATE.transitPositions = STATE.payload.transit.positions;
      STATE.transitAspects = STATE.payload.transit.aspects;
      var sl = el("transit-slider");
      if (sl) {
        sl.dataset.centerMs = String(STATE.transitEpochMs);
        sl.min = String(STATE.transitEpochMs - 180 * 86400000);
        sl.max = String(STATE.transitEpochMs + 180 * 86400000);
      }
    }

    document.querySelectorAll("#view-tabs button").forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.view = btn.getAttribute("data-view");
        if (STATE.view === "vedic") {
          STATE.activeTab = "vedic";
          document.querySelectorAll("#sidebar-tabs button").forEach(function (tb) {
            tb.classList.toggle("active", tb.getAttribute("data-tab") === "vedic");
          });
          document.querySelectorAll(".tab-pane").forEach(function (p) {
            p.classList.toggle("active", p.id === "tab-vedic");
          });
        }
        renderHeader();
        renderStage();
      });
    });

    el("btn-theme").addEventListener("click", function () {
      STATE.theme = STATE.theme === "astrolabe" ? "manuscript" : "astrolabe";
      document.documentElement.setAttribute("data-theme", STATE.theme);
      renderHeader();
      renderStage();
    });

    el("btn-export-svg").addEventListener("click", exportSvg);

    document.querySelectorAll("#sidebar-tabs button").forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.activeTab = btn.getAttribute("data-tab");
        document.querySelectorAll("#sidebar-tabs button").forEach(function (b) {
          b.classList.toggle("active", b === btn);
        });
        document.querySelectorAll(".tab-pane").forEach(function (p) {
          p.classList.toggle("active", p.id === "tab-" + STATE.activeTab);
        });
      });
    });

    el("sel-aspect-mode").addEventListener("change", function (e) {
      STATE.aspectMode = e.target.value;
      if (STATE.view === "natal") renderStage();
      renderDetailCard();
    });
    el("chk-outer").addEventListener("change", function (e) {
      STATE.showOuter = e.target.checked;
      renderStage();
      renderRoster();
      renderTransitAspectsTable();
    });
    el("chk-lots").addEventListener("change", function (e) {
      STATE.showLots = e.target.checked;
      if (STATE.view === "natal") renderStage();
    });

    el("btn-play").addEventListener("click", togglePlay);
    var expandTransitsBtn = el("btn-expand-transits");
    if (expandTransitsBtn) {
      expandTransitsBtn.addEventListener("click", function () {
        STATE.view = "biwheel";
        renderHeader();
        renderStage();
      });
    }
    el("sel-speed").addEventListener("change", function (e) {
      STATE.speedSecPerSec = Number(e.target.value);
    });
    el("transit-slider").addEventListener("input", function (e) {
      if (STATE.view !== "biwheel") {
        STATE.view = "biwheel";
        renderHeader();
      }
      setTransitEpoch(Number(e.target.value));
    });
    el("transit-datetime").addEventListener("change", function (e) {
      var parsed = Date.parse(e.target.value);
      if (!isNaN(parsed)) {
        if (STATE.view !== "biwheel") {
          STATE.view = "biwheel";
          renderHeader();
        }
        setTransitEpoch(parsed);
      }
    });
    document.querySelectorAll("[data-step-ms]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        if (STATE.view !== "biwheel") {
          STATE.view = "biwheel";
          renderHeader();
        }
        var step = btn.getAttribute("data-step-ms");
        var nextMs = step === "now" ? Date.now() : ((STATE.transitEpochMs || Date.now()) + Number(step));
        setTransitEpoch(nextMs);
      });
    });

    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && STATE.selectedId) {
        STATE.selectedId = null;
        applyHighlight();
        renderDetailCard();
        renderRoster();
      }
    });

    if (STATE.serverMode) {
      var drawer = el("chart-drawer");
      var editBtn = el("btn-edit-drawer");
      if (editBtn && drawer) {
        editBtn.addEventListener("click", function () {
          drawer.classList.toggle("open");
        });
      }
      var presetWrap = el("city-presets");
      if (presetWrap) {
        PRESETS.forEach(function (city) {
          var b = document.createElement("button");
          b.type = "button";
          b.className = "btn btn-sm";
          b.textContent = city.name;
          b.addEventListener("click", function () {
            el("f-lat").value = city.lat;
            el("f-lon").value = city.lon;
            el("f-tz").value = city.tz;
          });
          presetWrap.appendChild(b);
        });
      }
      populateDrawer();
      var form = el("chart-form");
      if (form) form.addEventListener("submit", submitChartForm);
    }

    refreshAll();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
"""


def render_html(
    payload_or_subject: Subject | dict[str, Any],
    *,
    theme: str = "astrolabe",
    server_mode: bool = False,
    title: str | None = None,
) -> str:
    """Render a self-contained interactive HTML studio workspace (offline or server-backed)."""
    if theme not in THEMES:
        raise ValueError(f"Unknown theme {theme!r}; expected one of {tuple(THEMES)}")

    if isinstance(payload_or_subject, Subject):
        payload = chart_payload(
            payload_or_subject,
            include_vedic=True,
            include_keyframes=not server_mode,
            include_stars=True,
        )
    elif isinstance(payload_or_subject, dict):
        payload = payload_or_subject
    else:
        raise TypeError(
            f"Expected Subject or chart_payload dict, got {type(payload_or_subject).__name__}"
        )

    meta = payload.get("meta") or {}
    chart_name = str(meta.get("name", "Chart"))
    page_title = title or f"{chart_name}: Horoskopos Studio"

    config_obj = {
        "serverMode": bool(server_mode),
        "initialTheme": theme,
        "themes": THEMES,
        "constants": {
            "SIGNS": list(SIGNS),
            "SIGN_ABBR": SIGN_ABBR,
            "SIGN_GLYPHS": SIGN_GLYPHS,
            "SIGN_ELEMENTS": SIGN_ELEMENTS,
            "PLANET_GLYPHS": PLANET_GLYPHS,
            "VEDIC_ABBR": VEDIC_ABBR,
            "ASPECT_GLYPHS": ASPECT_GLYPHS,
            "LOT_GLYPHS": LOT_GLYPHS,
            "SOUTH_GRID_COORDS": {
                "Pisces": [0, 0],
                "Aries": [1, 0],
                "Taurus": [2, 0],
                "Gemini": [3, 0],
                "Cancer": [3, 1],
                "Leo": [3, 2],
                "Virgo": [3, 3],
                "Libra": [2, 3],
                "Scorpio": [1, 3],
                "Sagittarius": [0, 3],
                "Capricorn": [0, 2],
                "Aquarius": [0, 1],
            },
            "LOT_SHORT": {
                "Fortune": "Fo",
                "Spirit": "Sp",
                "Eros": "Er",
                "Necessity": "Ne",
                "Courage": "Co",
                "Victory": "Vi",
                "Nemesis": "Nm",
            },
            "PRESETS": _PRESET_CITIES,
        },
    }

    drawer_html = ""
    edit_btn_html = ""
    if server_mode:
        edit_btn_html = '<button type="button" class="btn" id="btn-edit-drawer">Edit Chart</button>'
        drawer_html = """
<section class="chart-drawer" id="chart-drawer">
  <form id="chart-form">
    <div class="drawer-grid">
      <div class="field"><label for="f-name">Name</label><input id="f-name" type="text" required></div>
      <div class="field"><label for="f-date">Date</label><input id="f-date" type="date" required></div>
      <div class="field"><label for="f-time">Time</label><input id="f-time" type="text" placeholder="HH:MM:SS" required></div>
      <div class="field"><label for="f-tz">Timezone</label><input id="f-tz" type="text" list="tz-presets" required></div>
      <div class="field"><label for="f-lat">Latitude</label><input id="f-lat" type="number" step="0.0001" required></div>
      <div class="field"><label for="f-lon">Longitude</label><input id="f-lon" type="number" step="0.0001" required></div>
      <div class="field"><label for="f-house">House System</label><select id="f-house"></select></div>
      <div class="field"><label for="f-polar">Polar Fallback</label>
        <select id="f-polar">
          <option value="">None (strict)</option>
          <option value="O">O: Porphyry</option>
          <option value="W">W: Whole Sign</option>
          <option value="A">A: Equal</option>
        </select>
      </div>
      <div class="field"><label for="f-zodiac">Zodiac</label>
        <select id="f-zodiac">
          <option value="tropical">Tropical</option>
          <option value="sidereal">Sidereal</option>
        </select>
      </div>
      <div class="field"><label for="f-ayanamsa">Ayanamsa</label><select id="f-ayanamsa"></select></div>
      <div class="field"><label for="f-perspective">Perspective</label>
        <select id="f-perspective">
          <option value="geocentric">Geocentric</option>
          <option value="topocentric">Topocentric</option>
          <option value="heliocentric">Heliocentric</option>
          <option value="barycentric">Barycentric</option>
        </select>
      </div>
      <div class="field"><label for="f-node">Node</label>
        <select id="f-node"><option value="true">True</option><option value="mean">Mean</option></select>
      </div>
      <div class="field"><label for="f-lilith">Lilith</label>
        <select id="f-lilith"><option value="mean">Mean</option><option value="true">True</option><option value="interpolated">Interpolated</option></select>
      </div>
    </div>
    <datalist id="tz-presets">
      <option value="UTC"></option>
      <option value="Europe/Istanbul"></option>
      <option value="Europe/London"></option>
      <option value="America/New_York"></option>
      <option value="Asia/Tokyo"></option>
      <option value="Asia/Kolkata"></option>
      <option value="Europe/Oslo"></option>
    </datalist>
    <div class="drawer-actions">
      <div class="preset-row"><span class="muted">City Presets:</span><span id="city-presets" class="preset-row"></span></div>
      <button type="submit" class="btn btn-accent">Recalculate Chart</button>
    </div>
    <div class="error-banner" id="drawer-error"></div>
  </form>
</section>"""

    css = _build_css()
    js = _build_js()
    payload_json = _safe_json_embed(payload)
    cfg_json = _safe_json_embed(config_obj)

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="{_html.escape(theme, quote=True)}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{_html.escape(page_title)}</title>
<style>
{css}
</style>
</head>
<body>
<div class="studio-shell">
  <header class="studio-bar">
    <div class="brand-wrap">
      <span class="brand-title">Horoskopos Studio</span>
      <span class="summary-pill" id="summary-pill"></span>
    </div>
    <div class="bar-controls">
      <div class="segmented" id="view-tabs">
        <button type="button" data-view="natal" class="active">Natal Wheel</button>
        <button type="button" data-view="biwheel">Bi-Wheel &amp; Transits</button>
        <button type="button" data-view="vedic">Vedic Chart</button>
      </div>
      <button type="button" class="btn" id="btn-theme">Theme: Manuscript</button>
      <button type="button" class="btn" id="btn-export-svg">Export SVG</button>
      {edit_btn_html}
    </div>
  </header>
  {drawer_html}
  <main class="workspace">
    <section class="stage-col">
      <div class="stage-card">
        <div id="stage-svg-wrap"></div>
      </div>
      <div class="scrubber-card scrubber-collapsed" id="scrubber-card">
        <div class="scrubber-top">
          <span class="scrubber-title">Transits <span class="muted mono" id="transit-label" style="font-weight:400;text-transform:none"></span></span>
          <button type="button" class="btn btn-sm" id="btn-expand-transits">Open Bi-Wheel</button>
          <div class="scrubber-controls">
            <button type="button" class="btn btn-sm" id="btn-play">Play</button>
            <select id="sel-speed" class="btn btn-sm">
              <option value="3600">1h/s</option>
              <option value="86400" selected>1d/s</option>
              <option value="604800">7d/s</option>
              <option value="2592000">30d/s</option>
            </select>
            <input type="datetime-local" id="transit-datetime">
          </div>
        </div>
        <div class="scrubber-slider-row">
          <input type="range" id="transit-slider" step="3600000">
        </div>
        <div class="step-row">
          <button type="button" class="btn btn-sm" data-step-ms="-31557600000">-1y</button>
          <button type="button" class="btn btn-sm" data-step-ms="-2592000000">-30d</button>
          <button type="button" class="btn btn-sm" data-step-ms="-604800000">-7d</button>
          <button type="button" class="btn btn-sm" data-step-ms="-86400000">-1d</button>
          <button type="button" class="btn btn-sm" data-step-ms="-3600000">-1h</button>
          <button type="button" class="btn btn-sm btn-accent" data-step-ms="now">Now</button>
          <button type="button" class="btn btn-sm" data-step-ms="3600000">+1h</button>
          <button type="button" class="btn btn-sm" data-step-ms="86400000">+1d</button>
          <button type="button" class="btn btn-sm" data-step-ms="604800000">+7d</button>
          <button type="button" class="btn btn-sm" data-step-ms="2592000000">+30d</button>
          <button type="button" class="btn btn-sm" data-step-ms="31557600000">+1y</button>
        </div>
      </div>
    </section>
    <aside class="sidebar-col">
      <div class="sidebar-tabs" id="sidebar-tabs">
        <button type="button" data-tab="inspector" class="active">Inspector</button>
        <button type="button" data-tab="hellenistic">Hellenistic</button>
        <button type="button" data-tab="vedic">Vedic</button>
      </div>
      <div class="sidebar-body">
        <div class="tab-pane active" id="tab-inspector">
          <div class="card">
            <div class="toolbar-row">
              <label class="checkbox-pill">Aspects:
                <select id="sel-aspect-mode">
                  <option value="degree">Degree (Moiety)</option>
                  <option value="modern">Degree (Modern)</option>
                  <option value="sign">Whole-Sign</option>
                </select>
              </label>
              <label class="checkbox-pill"><input type="checkbox" id="chk-outer" checked> Show Outer</label>
              <label class="checkbox-pill"><input type="checkbox" id="chk-lots" checked> Show Lots</label>
            </div>
          </div>
          <div class="card" id="detail-card"></div>
          <div class="card">
            <div class="card-h"><span>Chart Points</span><span class="muted">hover or click wheel</span></div>
            <div class="roster-grid" id="roster-chips"></div>
          </div>
          <div class="card" id="transit-aspects-card"></div>
        </div>
        <div class="tab-pane" id="tab-hellenistic"></div>
        <div class="tab-pane" id="tab-vedic"></div>
      </div>
    </aside>
  </main>
</div>
<script>
window.__HOROSKOPOS_STUDIO__ = {payload_json};
window.__STUDIO_CONFIG__ = {cfg_json};
</script>
<script>
{js}
</script>
</body>
</html>
"""


__all__ = ["render_html"]
