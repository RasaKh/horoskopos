# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Lunations (new / full moons) read against a natal chart.

    from horoskopos import Subject
    from horoskopos.lunations import lunations, progressed_lunation, to_markdown
    ls = lunations(Subject(...), "2026-12-01", "2027-06-01", location=(41.01, 28.98))
    print(to_markdown(ls))

For each lunation:
  * exact time (computed on ``horoskopos_core``)
  * degree and sign; natal whole-sign house it lands in; for full moons the house AXIS
    (Moon's house vs Sun's house: the two areas brought to a head)
  * eclipse flag (an eclipse maximum within 12 hours)
  * natal contacts of the lunation degree(s): conjunction / opposition / square within
    ``orb`` (trine/sextile within ``soft_orb``)
  * the lunation chart cast for ``location``: rising sign, MC, angular planets, and the
    lunation's ruler (domicile lord of the Moon's sign) with its natal house
  * links to the native's time lords (lord of the year, profected month sign, firdaria
    and releasing lords) and a ranking score (heuristic, see SCORE)

Also: personal lunar phase returns (the Sun-Moon angle of birth repeating each month) and
the progressed lunation cycle (~29.5-year arc of secondary progressions).
"""

from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass, field

import numpy as np
from horoskopos_core import apparent
from horoskopos_core.eclipses import classify_lunar_eclipse, classify_solar_eclipse
from horoskopos_core.houses import angles as core_angles
from horoskopos_core.time import jd_ut_to_datetime, julday, revjul, ut_to_tt

from horoskopos._core import ephemeris
from horoskopos.subject import Subject
from horoskopos.timelords import firdaria, zodiacal_releasing
from horoskopos.traditional import DOMICILE, OUTER, SIGNS, TRAD, Traditional, sep, sign_of

PHASES8 = ("new", "crescent", "first quarter", "gibbous", "full", "disseminating",
           "last quarter", "balsamic")
SCORE = {"new": 1.0, "full": 1.5, "phase_return": 0.5, "eclipse": 3.0,
         "contact": {"conjunction": 2.0, "opposition": 1.6, "square": 1.2, "trine": 0.8, "sextile": 0.6},
         "target": {"Sun": 1.5, "Moon": 1.5, "ASC": 1.5, "MC": 1.5, "Fortune": 1.0, "Spirit": 1.0},
         "time_lord": 1.25, "month_sign": 1.0}
ANGLES = {0: "conjunction", 180: "opposition", 90: "square", 120: "trine", 60: "sextile"}


@dataclass
class Lunation:
    date: str
    kind: str                       # "new moon" | "full moon" | "lunar phase return"
    moon: str
    sun: str
    moon_lon: float
    sun_lon: float
    natal_house: int                # house of the Moon's degree (new moon: the shared degree)
    axis: tuple | None              # full moon: (Moon's house, Sun's house)
    eclipse: str | None
    contacts: list = field(default_factory=list)
    chart: dict = field(default_factory=dict)
    ruler: dict = field(default_factory=dict)
    time_lord_links: list = field(default_factory=list)
    score: float = 0.0


def _fmt(lon: float) -> str:
    return f"{lon % 30:.1f}° {SIGNS[sign_of(lon)]}"


def _jd(d) -> float:
    if isinstance(d, str):
        d = dt.datetime.fromisoformat(d)
    if isinstance(d, dt.date) and not isinstance(d, dt.datetime):
        d = dt.datetime(d.year, d.month, d.day)
    if d.tzinfo is not None:
        d = d.astimezone(dt.timezone.utc)
    return julday(d.year, d.month, d.day, d.hour + d.minute / 60 + (d.second + d.microsecond / 1e6) / 3600)


def _iso(jd: float) -> str:
    y, m, d, h = revjul(jd)
    hh = int(h)
    mm = int(round((h - hh) * 60))
    if mm == 60:
        hh, mm = hh + 1, 0
    if hh >= 24:
        rolled = dt.datetime(y, m, d, tzinfo=dt.timezone.utc) + dt.timedelta(hours=hh, minutes=mm)
        return rolled.strftime("%Y-%m-%dT%H:%MZ")
    return f"{y:04d}-{m:02d}-{d:02d}T{hh:02d}:{mm:02d}Z"


def _elong(
    jd_ut: float,
    *,
    eph=None,
    precession: str = "vondrak",
    ayanamsa=None,
    mode: str = "apparent",
) -> tuple[float, float, float]:
    eph = eph or ephemeris()
    tt = float(ut_to_tt(jd_ut))
    m = float(apparent.apparent(eph, "moon", tt, precession=precession, mode=mode, ayanamsa=ayanamsa).lon)
    s = float(apparent.apparent(eph, "sun", tt, precession=precession, mode=mode, ayanamsa=ayanamsa).lon)
    return (m - s) % 360, m, s


def find_phase_times(
    jd0: float,
    jd1: float,
    angle: float,
    *,
    eph=None,
    precession: str = "vondrak",
    ayanamsa=None,
    mode: str = "apparent",
) -> list[float]:
    """All instants in [jd0, jd1] when the Moon-Sun elongation equals ``angle``."""
    eph = eph or ephemeris()
    step = 0.5
    jds = np.arange(jd0, jd1 + step + 1e-9, step, dtype=float)
    if jds.size < 2:
        return []
    tts = ut_to_tt(jds)
    m = apparent.apparent(eph, "moon", tts, precession=precession, mode=mode, ayanamsa=ayanamsa).lon
    s = apparent.apparent(eph, "sun", tts, precession=precession, mode=mode, ayanamsa=ayanamsa).lon
    e = ((m - s) - angle + 180.0) % 360.0 - 180.0
    mask = (e[:-1] < 0.0) & (e[1:] >= 0.0) & ((e[1:] - e[:-1]) < 90.0)
    if not np.any(mask):
        return []
    lo = jds[:-1][mask].copy()
    hi = jds[1:][mask].copy()
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        tt_mid = ut_to_tt(mid)
        mm = apparent.apparent(eph, "moon", tt_mid, precession=precession, mode=mode, ayanamsa=ayanamsa).lon
        sm = apparent.apparent(eph, "sun", tt_mid, precession=precession, mode=mode, ayanamsa=ayanamsa).lon
        em = ((mm - sm) - angle + 180.0) % 360.0 - 180.0
        go_right = em < 0.0
        lo = np.where(go_right, mid, lo)
        hi = np.where(go_right, hi, mid)
    ts = 0.5 * (lo + hi)
    return [float(t) for t in ts if jd0 <= t <= jd1]


def _eclipse_near(jd: float, kind: str, *, eph=None) -> str | None:
    eph = eph or ephemeris()
    ecl = classify_solar_eclipse(eph, jd) if kind == "new" else classify_lunar_eclipse(eph, jd)
    if ecl is None or abs(ecl.jd_ut - jd) > 0.5:
        return None
    return f"{ecl.etype} {ecl.kind} eclipse"


def _time_lords(s: Subject, t: Traditional, jd: float, fird, zr) -> tuple[str, str, set]:
    birth = s.local
    w_utc = jd_ut_to_datetime(jd)
    w_local = w_utc.astimezone(birth.tzinfo)
    age = w_local.year - birth.year - ((w_local.month, w_local.day) < (birth.month, birth.day))
    year_sign = (sign_of(t.asc) + age) % 12
    try:
        last_bd = dt.date(birth.year + age, birth.month, birth.day)
    except ValueError:
        last_bd = dt.date(birth.year + age, 2, 28)
    months = int((w_local.date() - last_bd).days // 30.4375)
    month_sign = (year_sign + months) % 12
    lords = {DOMICILE[year_sign]}
    if fird is not None:
        lords |= {p.ruler for p in fird if p.start <= w_utc < p.end}
        lords |= {p.sub_ruler for p in fird if p.start <= w_utc < p.end and p.sub_ruler}
        for tl in zr.values():
            for lvl in (1, 2):
                lords |= {p.ruler for p in tl.periods.get(lvl, []) if p.start <= w_utc < p.end}
    return DOMICILE[year_sign], SIGNS[month_sign], lords


def lunations(s: Subject, start, end, location: tuple[float, float] | None = None,
              phase_returns: bool = False, orb: float = 3.0, soft_orb: float = 2.0,
              time_lords: bool = True) -> list[Lunation]:
    t = Traditional(s)
    eph = ephemeris()
    st = s.settings
    ayan = st.ayanamsa if st.zodiac == "sidereal" else None
    elong_kw = {"eph": eph, "precession": st.precession, "ayanamsa": ayan, "mode": st.position}
    location = location or (s.lat, s.lon)
    jd0, jd1 = _jd(start), _jd(end)
    lots = t.lots()
    natal = {p: t.lon(p) for p in TRAD + OUTER}
    natal.update({"ASC": t.asc, "MC": t.mc, "Fortune": lots["Fortune"], "Spirit": lots["Spirit"],
                  "North Node": s.positions()["North Node"].lon, "South Node": s.positions()["South Node"].lon})

    fird, zr = None, {}
    if time_lords:
        end_dt = dt.datetime.fromisoformat(_iso(jd1).replace("Z", "+00:00")) + dt.timedelta(days=1)
        fird = firdaria(s.utc, t.is_day, end_dt=end_dt)
        zr = {lot: zodiacal_releasing(s.utc, lots[lot], max_level=2, end_dt=end_dt) for lot in ("Fortune", "Spirit")}

    plan = [("new moon", 0.0, "new"), ("full moon", 180.0, "full")]
    if phase_returns:
        natal_el = (natal["Moon"] - natal["Sun"]) % 360
        plan.append(("lunar phase return", natal_el, "phase_return"))

    dignities = t.dignities()
    out: list[Lunation] = []
    for label, angle, key in plan:
        for jd in find_phase_times(jd0, jd1, angle, **elong_kw):
            _, mlon, slon = _elong(jd, **elong_kw)
            ecl = _eclipse_near(jd, key, eph=eph) if key in ("new", "full") else None
            pts = {"Moon": mlon} if key == "new" else {"Moon": mlon, "Sun": slon}
            contacts = []
            for src, lon in pts.items():
                for p, pl in natal.items():
                    dd = sep(lon, pl)
                    for ang, name in ANGLES.items():
                        lim = orb if ang in (0, 90, 180) else soft_orb
                        if abs(dd - ang) <= lim:
                            contacts.append({"lunation_point": "lunation" if key == "new" else src,
                                             "natal": p, "aspect": name, "orb": round(abs(dd - ang), 2)})
            ordered = sorted(contacts, key=lambda c: (c["orb"], c["aspect"] != "conjunction"))
            if key == "full":
                # de-duplicate full-moon mirror contacts (Moon conj X == Sun opp X): keep the tighter wording
                seen, uniq = set(), []
                for c in ordered:
                    k = (c["natal"], round(c["orb"], 1))
                    if k not in seen:
                        seen.add(k)
                        uniq.append(c)
            else:
                uniq = ordered
            # lunation chart at location
            tt = float(ut_to_tt(jd))
            ang_res = core_angles(
                tt,
                jd,
                location[0],
                location[1],
                precession=st.precession,
                ayanamsa=ayan,
                eph=eph,
            )
            asc, mc = ang_res["ASC"], ang_res["MC"]
            plon = {
                p: float(apparent.apparent(eph, b, tt, precession=st.precession, mode=st.position, ayanamsa=ayan).lon)
                for p, b in (
                    ("Sun", "sun"), ("Moon", "moon"), ("Mercury", "mercury"), ("Venus", "venus"),
                    ("Mars", "mars"), ("Jupiter", "jupiter"), ("Saturn", "saturn"),
                )
            }
            angular = [p for p, v in plon.items()
                       if (sign_of(v) - sign_of(asc)) % 12 in (0, 3, 6, 9)
                       and min(sep(v, asc), sep(v, mc), sep(v, (asc + 180) % 360), sep(v, (mc + 180) % 360)) <= 8]
            ruler = DOMICILE[sign_of(mlon)]
            lun = Lunation(
                date=_iso(jd), kind=label, moon=_fmt(mlon), sun=_fmt(slon), moon_lon=mlon, sun_lon=slon,
                natal_house=t.house(mlon), axis=(t.house(mlon), t.house(slon)) if key == "full" else None,
                eclipse=ecl, contacts=uniq,
                chart={"asc": _fmt(asc), "mc": _fmt(mc), "asc_natal_house": t.house(asc),
                       "angular_planets": angular, "location": location},
                ruler={"planet": ruler, "natal_house": t.house(ruler),
                       "natal_condition": dignities[ruler]["dignities"] + dignities[ruler]["debilities"]
                       or ["peregrine"]})
            # score
            sc = SCORE[key] + (SCORE["eclipse"] if ecl else 0)
            for c in uniq:
                sc += SCORE["contact"][c["aspect"]] * SCORE["target"].get(c["natal"], 1.0) * (1 - c["orb"] / (orb + 1))
            if time_lords:
                lord_year, month_sign, lords = _time_lords(s, t, jd, fird, zr)
                touched = {c["natal"] for c in uniq}
                for who in sorted(touched & lords):
                    lun.time_lord_links.append(f"touches natal {who}, an active time lord")
                    sc *= SCORE["time_lord"]
                if lord_year in touched:
                    lun.time_lord_links.append(f"{lord_year} is lord of the year")
                if SIGNS[sign_of(mlon)] == month_sign or (key == "full" and SIGNS[sign_of(slon)] == month_sign):
                    lun.time_lord_links.append(f"falls in the profected month sign ({month_sign})")
                    sc += SCORE["month_sign"]
                if ruler in lords:
                    lun.time_lord_links.append(f"lunation ruler {ruler} is an active time lord")
            lun.score = round(sc, 2)
            out.append(lun)
    return sorted(out, key=lambda x: x.date)


def progressed_lunation(s: Subject, when) -> dict:
    """Secondary-progressed Sun-Moon phase at ``when`` (~29.5-year cycle) and the dates of
    the last and next progressed new and full moons."""
    eph = ephemeris()
    st = s.settings
    ayan = st.ayanamsa if st.zodiac == "sidereal" else None
    elong_kw = {"eph": eph, "precession": st.precession, "ayanamsa": ayan, "mode": st.position}
    njd = s.jd_ut
    tj = _jd(when)
    pj = njd + (tj - njd) / 365.2422
    el = _elong(pj, **elong_kw)[0]

    def real(prog_jd):  # progressed date -> calendar date
        return njd + (prog_jd - njd) * 365.2422

    def last_next(angle):
        back = find_phase_times(pj - 31, pj, angle, **elong_kw)
        fwd = find_phase_times(pj, pj + 31, angle, **elong_kw)
        return (_iso(real(back[-1]))[:10] if back else None, _iso(real(fwd[0]))[:10] if fwd else None)

    ln, nn = last_next(0.0)
    lf, nf = last_next(180.0)
    return {"elongation": round(el, 2), "phase": PHASES8[int(((el + 22.5) % 360) // 45)],
            "last_progressed_new_moon": ln, "next_progressed_new_moon": nn,
            "last_progressed_full_moon": lf, "next_progressed_full_moon": nf,
            "note": "Rudhyar's progressed lunation cycle: new = seed of a ~30-year cycle, first quarter = "
                    "crisis in action, full = fulfilment/visibility, last quarter = reorientation"}


def to_dicts(ls: list[Lunation]) -> list[dict]:
    return [asdict(x) for x in ls]


def to_markdown(ls: list[Lunation], min_score: float = 0.0) -> str:
    L = ["# Lunations", "- scores are ranking heuristics (horoskopos.lunations.SCORE), not probabilities"]
    for x in ls:
        if x.score < min_score:
            continue
        where = (f"natal H{x.natal_house}" if x.axis is None
                 else f"axis H{x.axis[0]} (Moon) / H{x.axis[1]} (Sun)")
        L.append(f"\n## {x.date[:16].replace('T', ' ')} UTC · {x.kind}{' · ' + x.eclipse.upper() if x.eclipse else ''}"
                 f" · score {x.score}")
        L.append(f"- Moon {x.moon}, Sun {x.sun}; {where}")
        if x.contacts:
            L.append("- natal contacts: " + "; ".join(
                f"{c['lunation_point']} {c['aspect']} {c['natal']} ({c['orb']}°)" for c in x.contacts))
        L.append(f"- ruler {x.ruler['planet']} (natal H{x.ruler['natal_house']}, {', '.join(x.ruler['natal_condition'])})")
        L.append(f"- lunation chart at {x.chart['location']}: ASC {x.chart['asc']} (natal H{x.chart['asc_natal_house']}), "
                 f"MC {x.chart['mc']}, angular: {', '.join(x.chart['angular_planets']) or 'none'}")
        if x.time_lord_links:
            L.append("- time lords: " + "; ".join(x.time_lord_links))
    return "\n".join(L)
