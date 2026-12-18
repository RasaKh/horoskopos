# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Chart -> structured facts for an LLM interpreter (JSON-able dict + Markdown).

    from horoskopos import Subject
    from horoskopos.facts import build_facts, to_markdown
    f = build_facts(Subject(...), schools=("traditional", "modern", "uranian"), when="2026-12-06")
    print(to_markdown(f))

Design rules
* Everything here is computed; nothing is interpreted. The interpreter (any LLM)
  reads these facts together with docs/reading-guide/.
* Every section names the convention it used, so readings can cite their rule.
* Sensitivity is reported (how far the birth time can move before the rising
  sign, MC sign or Moon sign changes) so readings can be honest about precision.
"""

from __future__ import annotations

import datetime as dt
import json

from horoskopos_core.apparent import apparent
from horoskopos_core.houses import angles as core_angles
from horoskopos_core.stars import star_position
from horoskopos_core.time import ut_to_tt

from horoskopos._core import ephemeris
from horoskopos.subject import Subject
from horoskopos.timelords import firdaria, zr_at_date
from horoskopos.traditional import (ASPECT_ANGLE, DOMICILE, OUTER, SIGNS, TRAD, Traditional,
                                   aspect_dict, sep, sign_of)

ELEMENT = ("fire", "earth", "air", "water")
MODALITY = ("cardinal", "fixed", "mutable")

# Fixed stars traditionally used (Ptolemaic magnitude-1/2 and the "royal" four).
FIXED_STARS = ("Aldebaran", "Regulus", "Antares", "Fomalhaut", "Algol", "Alcyone", "Spica",
               "Arcturus", "Sirius", "Vega", "Capella", "Pollux", "Castor", "Procyon",
               "Betelgeuse", "Rigel", "Bellatrix", "Deneb Algedi", "Achernar", "Canopus",
               "Zuben Elgenubi", "Zuben Eschamali", "Vindemiatrix", "Algorab", "Scheat", "Markab",
               "Alphecca", "Denebola", "Altair", "Deneb Adige", "Hamal", "Menkar", "Alphard",
               "Acrux", "Rasalhague", "Ras Algethi", "Facies", "Aculeus", "Acumen", "Sadalsuud")


def _fmt(lon: float) -> str:
    total_min = int(round((float(lon) % 360.0) * 60.0)) % (360 * 60)
    total_deg, minute = divmod(total_min, 60)
    sign_idx, deg = divmod(total_deg, 30)
    return f"{deg}°{minute:02d}' {SIGNS[sign_idx]}"


# ---------------------------------------------------------------- sensitivity
def sensitivity(s: Subject, max_minutes: int = 360) -> dict:
    """Minutes the birth time can move (earlier / later) before ASC sign, MC sign or
    Moon sign change."""
    eph = ephemeris()
    st = s.settings
    ayan = st.ayanamsa if st.zodiac == "sidereal" else None
    obs = (s.lat, s.lon, st.altitude_m) if st.perspective == "topocentric" else None
    base = {"ASC": sign_of(s.angles()["ASC"]), "MC": sign_of(s.angles()["MC"]),
            "Moon": sign_of(s.positions()["Moon"].lon)}
    out = {}
    for key in base:
        res = {}
        for direction, sgn in (("earlier", -1), ("later", 1)):
            found = None
            for m in range(1, max_minutes + 1):
                jd_ut = s.jd_ut + sgn * m / 1440
                jd_tt = float(ut_to_tt(jd_ut))
                if key == "Moon":
                    v = float(apparent(
                        eph,
                        "moon",
                        jd_tt,
                        precession=st.precession,
                        perspective=st.perspective,
                        observer=obs,
                        ut1=jd_ut,
                        mode=st.position,
                        ayanamsa=ayan,
                    ).lon)
                else:
                    ang = core_angles(
                        jd_tt,
                        jd_ut,
                        s.lat,
                        s.lon,
                        precession=st.precession,
                        ayanamsa=ayan,
                        eph=eph,
                    )
                    v = ang["ASC"] if key == "ASC" else ang["MC"]
                if sign_of(v) != base[key]:
                    found = m
                    break
            res[direction] = found
        out[key] = res
    return out


# ---------------------------------------------------------------- midpoints (Ebertin / Uranian)
def midpoint_hits(s: Subject, orb: float = 1.5, outer: bool = True) -> list[dict]:
    """Planets/angles standing on another pair's midpoint in hard aspect (90-degree dial:
    conjunction, semisquare, square, sesquiquadrate, opposition)."""
    pos = {n: p.lon for n, p in s.positions().items()
           if n in TRAD + (OUTER if outer else ()) + ("North Node",)}
    pos.update({"ASC": s.angles()["ASC"], "MC": s.angles()["MC"]})
    names = list(pos)
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            la, lb = pos[a], pos[b]
            mid = (la + ((lb - la) % 360) / 2) % 360
            if (lb - la) % 360 > 180:
                mid = (mid + 180) % 360  # nearer midpoint
            for c in names:
                if c in (a, b):
                    continue
                d = (pos[c] - mid) % 45
                d = min(d, 45 - d)
                if d <= orb:
                    ang = round(((pos[c] - mid) % 360) / 45) * 45 % 360
                    out.append({"point": c, "midpoint": f"{a}/{b}", "midpoint_lon": round(mid, 2),
                                "angle": ang, "orb": round(d, 2)})
    return sorted(out, key=lambda x: x["orb"])


# ---------------------------------------------------------------- fixed stars
def star_contacts(s: Subject, orb: float = 1.0) -> list[dict]:
    eph = ephemeris()
    st = s.settings
    ayan = st.ayanamsa if st.zodiac == "sidereal" else None
    pts = {n: p.lon for n, p in s.positions().items() if n in TRAD + OUTER + ("North Node",)}
    pts.update({"ASC": s.angles()["ASC"], "MC": s.angles()["MC"]})
    out = []
    for star in FIXED_STARS:
        try:
            pos = star_position(
                eph,
                star,
                s.jd_tt,
                precession=st.precession,
                ayanamsa=ayan,
            )
        except Exception:
            continue
        slon = float(pos.lon)
        for p, plon in pts.items():
            d = sep(slon, plon)
            if d <= orb:
                out.append({"star": star, "star_lon": round(slon, 2), "point": p,
                            "contact": "conjunction", "orb": round(d, 2)})
            elif abs(d - 180) <= orb and p in ("ASC", "MC"):
                out.append({"star": star, "star_lon": round(slon, 2), "point": p,
                            "contact": "opposition", "orb": round(abs(d - 180), 2)})
    return sorted(out, key=lambda x: x["orb"])


def _safe_replace_year(d: dt.datetime, year: int) -> dt.datetime:
    try:
        return d.replace(year=year)
    except ValueError:
        return d.replace(year=year, day=28)


# ---------------------------------------------------------------- time lords
def time_lords(s: Subject, when: dt.datetime) -> dict:
    """Profection (year + month), firdaria (all levels), zodiacal releasing from
    Fortune and Spirit (L1-L4) at ``when``."""
    t = Traditional(s)
    bday = s.local
    w_local = when.replace(tzinfo=bday.tzinfo) if when.tzinfo is None else when.astimezone(bday.tzinfo)
    w_utc = w_local.astimezone(dt.timezone.utc)
    out: dict = {"as_of": w_local.isoformat()}
    # profection: whole-sign, from ASC, one sign per year
    age = w_local.year - bday.year - ((w_local.month, w_local.day) < (bday.month, bday.day))
    asc_sign = sign_of(t.asc)
    sg = (asc_sign + age) % 12
    last_bd = _safe_replace_year(bday, bday.year + age)
    next_bd = _safe_replace_year(bday, bday.year + age + 1)
    months = int((w_local - last_bd).days // 30.4375)
    msg = (sg + months) % 12
    out["profection"] = {
        "age": age, "year_house": age % 12 + 1, "year_sign": SIGNS[sg], "lord_of_year": DOMICILE[sg],
        "lord_of_year_natal_house": t.house(DOMICILE[sg]),
        "year_runs": f"{last_bd.date()} -> {next_bd.date()}",
        "month_sign": SIGNS[msg], "lord_of_month": DOMICILE[msg],
        "note": "whole-sign annual profection from the ASC; monthly = +1 sign per 30.44 days from birthday",
        "planets_in_year_sign": [p for p in TRAD if sign_of(t.lon(p)) == sg],
    }
    fd = []
    for per in firdaria(s.utc, t.is_day, end_dt=max(w_utc, s.utc) + dt.timedelta(days=1)):
        if per.start <= w_utc < per.end:
            fd.append({"level": per.level, "ruler": per.ruler, "sub_ruler": per.sub_ruler,
                       "start": per.start.date().isoformat(), "end": per.end.date().isoformat()})
    out["firdaria"] = {"preset": "abu_mashar", "current": fd}
    lots = t.lots()
    zr = {}
    for lot in ("Fortune", "Spirit"):
        snap = zr_at_date(s.utc, lots[lot], w_utc)
        levels = []
        for lv in ("l1", "l2", "l3", "l4"):
            p = getattr(snap, lv, None)
            if p is None:
                continue
            levels.append({"level": lv.upper(), "sign": p.sign, "ruler": p.ruler,
                           "start": p.start.date().isoformat(), "end": p.end.date().isoformat(),
                           "angular_to_lot": p.is_angular, "peak": p.is_peak,
                           "loosing_of_bond": p.is_loosing_bond})
        zr[lot] = {"lot_sign": snap.lot_sign, "levels": levels}
    out["zodiacal_releasing"] = zr
    from horoskopos.lunations import progressed_lunation
    out["progressed_lunation"] = progressed_lunation(s, w_local)
    return out


# ---------------------------------------------------------------- build
def build_facts(s: Subject, schools=("traditional", "modern", "uranian"), when=None,
                stars: bool = True) -> dict:
    t = Traditional(s, include_outer="modern" in schools)
    st = s.settings
    f: dict = {
        "meta": {
            "name": s.name, "local_time": s.local.isoformat(), "utc": s.utc.isoformat(),
            "lat": s.lat, "lon": s.lon, "tz": s.tz,
            "settings": {"house_system_core": st.house_system, "traditional_houses": "whole sign",
                         "zodiac": st.zodiac, "ayanamsa": st.ayanamsa if st.zodiac == "sidereal" else None,
                         "node": st.node, "lilith": st.lilith, "position": st.position},
            "schools_included": list(schools),
        },
        "sensitivity_minutes": sensitivity(s),
        "angles": {k: {"lon": round(v, 4), "pos": _fmt(v), "whole_sign_house": t.house(v)}
                   for k, v in s.angles().items() if k in ("ASC", "MC", "DSC", "IC", "Vertex")},
        "placements": t.placements(),
        "sect": t.sect(),
        "dignities": t.dignities(),
        "solar_phase": t.solar_phase(),
        "house_rulers": t.house_rulers(),
        "aspects_by_sign": [aspect_dict(a) for a in t.aspects("sign", include_outer=False)],
        "aspects_by_degree_moiety": [aspect_dict(a) for a in t.aspects("degree", "moiety", include_outer=False)],
        "aversions": t.aversions(),
        "receptions": t.receptions(),
        "dispositors": t.dispositors(),
        "testimonies": t.testimonies(),
        "enclosures": t.enclosures(),
        "lots": {k: {"lon": round(v, 4), "pos": _fmt(v), "house": t.house(v),
                     "lord": __import__("horoskopos.traditional", fromlist=["DOMICILE"]).DOMICILE[sign_of(v)]}
                 for k, v in t.lots().items()},
    }
    pos = s.positions()
    counts = {"element": {e: [] for e in ELEMENT}, "modality": {m: [] for m in MODALITY}}
    for p in TRAD + ("ASC",):
        lon = t.lon(p)
        counts["element"][ELEMENT[sign_of(lon) % 4]].append(p)
        counts["modality"][MODALITY[sign_of(lon) % 3]].append(p)
    f["balance"] = counts
    moon_sun = (pos["Moon"].lon - pos["Sun"].lon) % 360
    f["lunation"] = {"elongation": round(moon_sun, 2),
                     "phase": ["new", "crescent", "first quarter", "gibbous", "full", "disseminating",
                               "last quarter", "balsamic"][int(((moon_sun + 22.5) % 360) // 45)],
                     "prenatal_eclipse_hint": "Moon within 12 deg of a node near a lunation"
                     if (sep(pos["Moon"].lon, pos["North Node"].lon) < 12 or sep(pos["Moon"].lon, pos["South Node"].lon) < 12)
                     and (moon_sun < 15 or abs(moon_sun - 180) < 15 or moon_sun > 345) else None}
    if "modern" in schools:
        f["modern"] = {
            "outer_planets": {p: {"pos": _fmt(pos[p].lon), "house_whole_sign": t.house(pos[p].lon),
                                  "house_quadrant": s.house_of(pos[p].lon), "retrograde": pos[p].retrograde}
                              for p in OUTER},
            "aspects_modern_orbs": [aspect_dict(a) for a in t.aspects("degree", "modern", include_outer=True)],
            "nodes_and_points": {n: _fmt(pos[n].lon) for n in ("North Node", "South Node", "Lilith", "Chiron")
                                 if n in pos},
            "quadrant_houses": {"system": st.house_system,
                                "cusps": [_fmt(c) for c in s.houses()] if len(s.houses()) == 12 else None},
            "modern_rulers": {"Scorpio": "Pluto", "Aquarius": "Uranus", "Pisces": "Neptune"},
        }
    if "uranian" in schools:
        f["uranian_midpoints"] = midpoint_hits(s)
    if stars:
        f["fixed_stars"] = star_contacts(s)
    if when is not None:
        if isinstance(when, str):
            when = dt.datetime.fromisoformat(when)
        if when.tzinfo is None:
            when = when.replace(tzinfo=s.local.tzinfo)
        f["time_lords"] = time_lords(s, when)
    return f


def to_json(f: dict) -> str:
    return json.dumps(f, indent=1, default=str, ensure_ascii=False)


def to_markdown(f: dict) -> str:
    """Compact, token-efficient rendering for LLM context."""
    L = []
    m = f["meta"]
    L.append(f"# Chart facts: {m['name']}")
    L.append(f"- Born {m['local_time']} (UTC {m['utc']}), lat {m['lat']}, lon {m['lon']}, tz {m['tz']}")
    L.append(f"- Settings: {m['settings']}")
    sens = f["sensitivity_minutes"]
    L.append("- Birth-time sensitivity (minutes earlier/later before sign changes): " +
             "; ".join(f"{k} {v['earlier']}/{v['later']}" for k, v in sens.items()))
    L.append("\n## Angles")
    for k, v in f["angles"].items():
        L.append(f"- {k} {v['pos']} (whole-sign house {v['whole_sign_house']})")
    sct = f["sect"]
    L.append(f"\n## Sect\n- {sct['chart']} chart; sect light {sct['sect_light']}; benefic of sect "
             f"{sct['benefic_of_sect']}, contrary {sct['benefic_contrary']}; malefic of sect "
             f"{sct['malefic_of_sect']}, contrary {sct['malefic_contrary']}; Mercury {sct['mercury_sect']}")
    L.append("\n## Placements (whole-sign houses)")
    L.append("| point | position | house | angularity | joy | R | dignity (Lilly) | solar phase | halb/hayz |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for p, v in f["placements"].items():
        d = f["dignities"].get(p)
        dig = (",".join(d["dignities"] + d["debilities"]) or "peregrine") + f" ({d['lilly_score']:+d})" if d else ""
        sp = f["solar_phase"].get(p, {})
        sph = (sp.get("state", "") + (" " + ("oriental" if sp.get("oriental") else "occidental")
                                      if sp.get("oriental") is not None else "")
               + (f", Moon {sp['moon_phase']}" if "moon_phase" in sp else "")) if sp else ""
        sp_p = sct["planets"].get(p)
        hh = f"{'halb' if sp_p['halb'] else '-'}/{'hayz' if sp_p['hayz'] else '-'}" if sp_p else ""
        L.append(f"| {p} | {v['degree']}° {v['sign']} | {v['house']} | {v['angularity']}"
                 f"{' (averse to ASC)' if v['averse_to_asc'] else ''} | {'yes' if v['in_joy'] else ''} | "
                 f"{'R' if v['retrograde'] else ''} | {dig} | {sph} | {hh} |")
    L.append("\n## Bound / face lords")
    for p, d in f["dignities"].items():
        L.append(f"- {p}: domicile lord {d['domicile_lord']}, exaltation lord {d['exaltation_lord']}, "
                 f"bound {d['bound_lord']}, face {d['face_lord']}, triplicity {d['triplicity_lords']}")
    L.append("\n## House rulers (whole sign)")
    for r in f["house_rulers"]:
        L.append(f"- H{r['house']} {r['sign']}: lord {r['lord']} in H{r['lord_in_house']} ({r['lord_in_sign']})"
                 f"{'' if r['lord_sees_house'] else ' - lord AVERSE to its house'}"
                 + (f"; occupants {', '.join(r['occupants'])}" if r['occupants'] else "")
                 + (f"; modern co-ruler {r['modern_co_ruler']}" if r['modern_co_ruler'] else ""))
    L.append("\n## Aspects by sign (Hellenistic; orb shows intensity)")
    for a in f["aspects_by_sign"]:
        L.append(f"- {a['a']} {a['kind']} {a['b']}: {a['orb']}° {'applying' if a['applying'] else 'separating' if a['applying'] is not None else ''}"
                 f"{'' if a['within_orb'] else ' (wide, outside moieties)'}"
                 + (f"; {a['overcoming']} overcomes" if a['overcoming'] else ""))
    oos = [a for a in f["aspects_by_degree_moiety"] if a["out_of_sign"]]
    if oos:
        L.append("\n## Out-of-sign degree aspects (count in modern practice, void by sign)")
        for a in oos:
            L.append(f"- {a['a']} {a['kind']} {a['b']}: {a['orb']}°")
    L.append("\n## Aversions (cannot see each other by sign)")
    L.append("- " + "; ".join(f"{a}-{b} ({k})" for a, b, k in f["aversions"]))
    L.append("\n## Receptions")
    for r in f["receptions"]:
        if r["type"] == "mutual":
            L.append(f"- MUTUAL {r['a']}<->{r['b']} by {', '.join(r['by'])}"
                     f" ({'in ' + r['in_aspect'] if r['in_aspect'] else 'no aspect: in aversion'})")
        else:
            L.append(f"- {r['receiver']} receives {r['received']} ({', '.join(r['by'])}, via {r['in_aspect']})")
    d = f["dispositors"]
    L.append(f"\n## Dispositors\n- final: {d['final_dispositors'] or 'none'}; mutual loops: {d['mutual_loops'] or 'none'}")
    L.append("\n## Testimony (benefic/malefic contacts; simplified Antiochus conditions)")
    for p, v in f["testimonies"].items():
        if v["maltreatment"] or v["bonification"]:
            L.append(f"- {p}: maltreated by {v['maltreatment'] or '-'}; bonified by {v['bonification'] or '-'}")
    if f["enclosures"]:
        L.append("- enclosure: " + ", ".join(f"{p} by {k}" for p, k in f["enclosures"].items()))
    L.append("\n## Lots (Hermetic, night-reversed where applicable)")
    for k, v in f["lots"].items():
        L.append(f"- {k}: {v['pos']}, H{v['house']}, lord {v['lord']}")
    b = f["balance"]
    L.append("\n## Balance (7 planets + ASC)")
    L.append("- elements: " + ", ".join(f"{e} {len(v)} ({', '.join(v)})" for e, v in b["element"].items()))
    L.append("- modalities: " + ", ".join(f"{e} {len(v)} ({', '.join(v)})" for e, v in b["modality"].items()))
    L.append(f"- lunation phase: {f['lunation']['phase']} ({f['lunation']['elongation']}°)"
             + (f"; {f['lunation']['prenatal_eclipse_hint']}" if f["lunation"]["prenatal_eclipse_hint"] else ""))
    if "modern" in f:
        mo = f["modern"]
        L.append("\n## Modern layer")
        for p, v in mo["outer_planets"].items():
            L.append(f"- {p} {v['pos']}, whole-sign H{v['house_whole_sign']}, quadrant H{v['house_quadrant']}"
                     f"{' R' if v['retrograde'] else ''}")
        L.append("- points: " + ", ".join(f"{k} {v}" for k, v in mo["nodes_and_points"].items()))
        L.append("- aspects (modern orbs, incl. outer planets):")
        for a in mo["aspects_modern_orbs"]:
            if set((a["a"], a["b"])) & set(OUTER) or a["out_of_sign"]:
                L.append(f"  - {a['a']} {a['kind']} {a['b']} {a['orb']}°"
                         f"{' (out of sign)' if a['out_of_sign'] else ''}")
        if mo["quadrant_houses"]["cusps"]:
            L.append(f"- {mo['quadrant_houses']['system']} cusps: " + ", ".join(mo["quadrant_houses"]["cusps"]))
    if f.get("uranian_midpoints"):
        L.append("\n## Midpoint hits (Ebertin/Uranian, 90° dial, orb ≤1.5°)")
        for h in f["uranian_midpoints"][:40]:
            L.append(f"- {h['point']} = {h['midpoint']} ({h['angle']}°, orb {h['orb']}°)")
    if f.get("fixed_stars"):
        L.append("\n## Fixed stars (≤1°, conjunctions; oppositions to angles)")
        for h in f["fixed_stars"]:
            L.append(f"- {h['star']} {h['contact']} {h['point']} (orb {h['orb']}°)")
    if "time_lords" in f:
        tl = f["time_lords"]
        pr = tl["profection"]
        L.append(f"\n## Time lords as of {tl['as_of']}")
        L.append(f"- profection: age {pr['age']}, H{pr['year_house']} {pr['year_sign']}, lord of year "
                 f"{pr['lord_of_year']} (natal H{pr['lord_of_year_natal_house']}), runs {pr['year_runs']}; "
                 f"month sign {pr['month_sign']} (lord {pr['lord_of_month']})"
                 + (f"; natal planets in year sign: {', '.join(pr['planets_in_year_sign'])}" if pr['planets_in_year_sign'] else ""))
        L.append("- firdaria: " + "; ".join(f"L{x['level']} {x['ruler']}{'/' + x['sub_ruler'] if x['sub_ruler'] else ''}"
                                            f" {x['start']}->{x['end']}" for x in tl["firdaria"]["current"]))
        pl = tl.get("progressed_lunation")
        if pl:
            L.append(f"- progressed lunation: {pl['phase']} ({pl['elongation']}°); last progressed new moon "
                     f"{pl['last_progressed_new_moon']}, next progressed full moon {pl['next_progressed_full_moon']}")
        for lot, z in tl["zodiacal_releasing"].items():
            L.append(f"- ZR from {lot} ({z['lot_sign']}): " + " | ".join(
                f"{x['level']} {x['sign']}/{x['ruler']} {x['start']}->{x['end']}"
                + (" PEAK" if x["peak"] else " angular" if x["angular_to_lot"] else "")
                + (" LOOSING-OF-BOND" if x["loosing_of_bond"] else "") for x in z["levels"]))
    return "\n".join(L)
