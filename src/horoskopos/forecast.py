# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""forecast(): every timing technique merged into one ranked, dated timeline.

    from horoskopos import Subject
    from horoskopos.forecast import forecast
    fc = forecast(Subject(...), "2026-09-05", "2027-09-05", location=(41.01, 28.98))
    print(fc.to_markdown())          # events + top clusters
    fc.events / fc.clusters()        # structured

Techniques (each event names its technique and the rule used):
  transits      slow planets (+ optional Mars) exact to natal points, every pass,
                retrograde state, whether the aspect also holds by sign
  stations      retrograde/direct stations, flagged when on a natal point
  ingresses     slow planets changing sign = entering a natal whole-sign house
  eclipses      solar/lunar eclipses, natal points within 3 deg (conj/opp) or 1.5 (square)
  profections   annual (and optional monthly) whole-sign profections, lord of year
  firdaria      major/sub period changes (Abu Ma'shar, via horoskopos.timelords)
  releasing     zodiacal releasing from Fortune and Spirit, L1-L3, peaks & loosing of bond
  returns       solar returns (and optional lunar returns) cast for ``location``
  progressions  secondary progressed Moon sign changes and aspects to natal points,
                progressed Sun sign change
  solar_arc     solar-arc directed points conjunct/square/opposite natal angles & lights
  lunations     new and full moons with natal contacts, house axis, lunation chart at
                ``location`` and time-lord links (horoskopos.lunations; eclipses stay
                under "eclipses")

Scores are heuristics (documented in SCORING) meant to rank, not to measure.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass, field

import numpy as np
from horoskopos_core import apparent, lunar
from horoskopos_core.eclipses import find_eclipses
from horoskopos_core.houses import angles as core_angles
from horoskopos_core.time import julday, revjul, ut_to_tt

from horoskopos._core import ephemeris
from horoskopos.subject import Subject
from horoskopos.timelords import firdaria, zodiacal_releasing
from horoskopos.traditional import (DOMICILE, OUTER, SIGNS, TRAD, Traditional, sep, sign_of)

MOVERS = {"Jupiter": "jupiter", "Saturn": "saturn", "Uranus": "uranus",
          "Neptune": "neptune", "Pluto": "pluto", "North Node": "north_node"}
FAST = {"Mars": "mars", "Sun": "sun", "Venus": "venus", "Mercury": "mercury"}
ASPECTS = {0: "conjunction", 60: "sextile", 90: "square", 120: "trine", 180: "opposition"}

SCORING = {
    "mover": {"Pluto": 5, "Neptune": 5, "Uranus": 5, "Saturn": 4, "Jupiter": 3, "North Node": 2,
              "Mars": 1, "Sun": 0.7, "Venus": 0.5, "Mercury": 0.5},
    "target": {"Sun": 3, "Moon": 3, "ASC": 3, "MC": 3, "Mercury": 2, "Venus": 2, "Mars": 2,
               "Jupiter": 2, "Saturn": 2, "Fortune": 1.5, "Spirit": 1.5, "Uranus": 1, "Neptune": 1,
               "Pluto": 1, "North Node": 1},
    "aspect": {"conjunction": 1.0, "opposition": 0.9, "square": 0.9, "trine": 0.6, "sextile": 0.4},
    "bonus": {"asc_ruler": 1.0, "lord_of_year": 1.5, "sect_light": 0.5, "time_lord_multiplier": 1.25},
    "fixed": {"eclipse_hit": 8, "eclipse": 2, "profection_year": 6, "profection_month": 1,
              "firdaria_major": 9, "firdaria_sub": 5, "zr_l1": 9, "zr_l2": 6, "zr_l3": 3,
              "zr_peak_bonus": 3, "zr_loosing_bonus": 3, "solar_return": 6, "lunar_return": 1,
              "prog_moon_sign": 4, "prog_moon_aspect": 3, "prog_sun_sign": 7, "solar_arc": 7,
              "station_on_point": 4, "ingress": 2},
}


@dataclass
class Event:
    date: str
    kind: str
    title: str
    score: float
    detail: dict = field(default_factory=dict)
    why: list = field(default_factory=list)

    @property
    def day(self) -> dt.date:
        return dt.date.fromisoformat(self.date[:10])


def _jd(d) -> float:
    if isinstance(d, str):
        d = dt.datetime.fromisoformat(d)
    if isinstance(d, dt.date) and not isinstance(d, dt.datetime):
        d = dt.datetime(d.year, d.month, d.day)
    if d.tzinfo is not None:
        d = d.astimezone(dt.timezone.utc)
    return julday(d.year, d.month, d.day, d.hour + d.minute / 60 + (d.second + d.microsecond / 1e6) / 3600)


def _date(jd: float) -> str:
    y, m, d, h = revjul(jd)
    hh = int(h)
    mm = int(round((h - hh) * 60))
    if mm == 60:
        hh, mm = hh + 1, 0
    if hh >= 24:
        rolled = dt.datetime(y, m, d, tzinfo=dt.timezone.utc) + dt.timedelta(hours=hh, minutes=mm)
        return rolled.strftime("%Y-%m-%dT%H:%MZ")
    return f"{y:04d}-{m:02d}-{d:02d}T{hh:02d}:{mm % 60:02d}Z"


def _lon_batch(
    jds_ut: np.ndarray,
    body: str,
    *,
    eph,
    precession: str = "vondrak",
    ayanamsa=None,
    mode: str = "apparent",
    node: str = "true",
    need_speed: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    tts = ut_to_tt(jds_ut)
    if body == "north_node":
        pt = (
            lunar.true_node(eph, tts, precession=precession, ayanamsa=ayanamsa)
            if node == "true"
            else lunar.mean_node(tts, precession=precession, ayanamsa=ayanamsa, eph=eph)
        )
        return np.asarray(pt.lon, dtype=float), np.asarray(pt.speed, dtype=float)
    lons = np.asarray(
        apparent.apparent(eph, body, tts, precession=precession, mode=mode, ayanamsa=ayanamsa).lon,
        dtype=float,
    )
    if not need_speed:
        return lons, np.zeros_like(lons)
    spds = np.asarray(
        apparent.longitude_speed(eph, body, tts, precession=precession, mode=mode, ayanamsa=ayanamsa),
        dtype=float,
    )
    return lons, spds


def _lon(jd_ut: float, body: str, **kw) -> tuple[float, float]:
    lons, spds = _lon_batch(np.array([jd_ut], dtype=float), body, **kw)
    return float(lons[0]), float(spds[0])


class Forecast:
    def __init__(self, subject: Subject, events: list[Event], start: str, end: str, location):
        self.subject, self.events, self.start, self.end, self.location = subject, events, start, end, location

    def by_kind(self, kind: str) -> list[Event]:
        return [e for e in self.events if e.kind == kind]

    def top(self, n: int = 20) -> list[Event]:
        return sorted(self.events, key=lambda e: -e.score)[:n]

    def clusters(self, window_days: int = 30, n: int = 5) -> list[dict]:
        """Highest-scoring non-overlapping windows: where techniques stack up."""
        evs = sorted(self.events, key=lambda e: e.day)
        if not evs:
            return []
        first, last = evs[0].day, evs[-1].day
        cands = []
        d = first
        while d <= last:
            win = [e for e in evs if d <= e.day < d + dt.timedelta(days=window_days)]
            kinds = {e.kind for e in win}
            score = sum(e.score for e in win) * (1 + 0.15 * (len(kinds) - 1))  # convergence bonus
            cands.append((score, d, win))
            d += dt.timedelta(days=5)
        cands.sort(key=lambda x: -x[0])
        chosen = []
        for score, d, win in cands:
            if all(abs((d - c["start"]).days) >= window_days for c in chosen):
                chosen.append({"start": d, "end": d + dt.timedelta(days=window_days), "score": round(score, 1),
                               "techniques": sorted({e.kind for e in win}),
                               "events": sorted(win, key=lambda e: -e.score)[:8]})
            if len(chosen) == n:
                break
        return sorted(chosen, key=lambda c: c["start"])

    def to_dicts(self) -> list[dict]:
        return [asdict(e) for e in self.events]

    def to_markdown(self, min_score: float = 0.0, clusters: int = 5) -> str:
        loc = self.location
        L = [f"# Forecast {self.start} -> {self.end}",
             f"- returns cast for lat/lon {loc[0]}, {loc[1]}",
             "- scores are ranking heuristics (see horoskopos.forecast.SCORING), not probabilities",
             "\n## Strongest windows (techniques converging)"]
        for c in self.clusters(n=clusters):
            L.append(f"\n### {c['start']} -> {c['end']} (score {c['score']}; {', '.join(c['techniques'])})")
            for e in c["events"]:
                L.append(f"- {e.date[:10]} {e.title}" + (f" — {'; '.join(e.why)}" if e.why else ""))
        L.append("\n## All events")
        for e in sorted(self.events, key=lambda e: e.date):
            if e.score >= min_score:
                L.append(f"- {e.date[:10]} [{e.kind}] {e.title} (score {e.score})"
                         + (f" — {'; '.join(e.why)}" if e.why else ""))
        return "\n".join(L)


def forecast(s: Subject, start, end, location: tuple[float, float] | None = None,
             include_mars: bool = False, monthly_profections: bool = False, lunar_returns: bool = False,
             orb: float = 1.0, include_lunations: bool = True) -> Forecast:
    orb = float(orb)
    if not (np.isfinite(orb) and orb > 0):
        raise ValueError(f"orb must be finite and > 0, got {orb!r}")
    t = Traditional(s)
    eph = ephemeris()
    st = s.settings
    ayan = st.ayanamsa if st.zodiac == "sidereal" else None
    lon_kw = {"eph": eph, "precession": st.precession, "ayanamsa": ayan, "mode": st.position, "node": st.node}
    location = location or (s.lat, s.lon)
    jd0, jd1 = _jd(start), _jd(end)
    ev: list[Event] = []
    sect = t.sect()
    asc_ruler = DOMICILE[sign_of(t.asc)]
    lots = t.lots()
    natal = {p: t.lon(p) for p in TRAD + OUTER}
    natal.update({"ASC": t.asc, "MC": t.mc, "Fortune": lots["Fortune"], "Spirit": lots["Spirit"],
                  "North Node": s.positions()["North Node"].lon})
    birth = s.local

    # ---------------- time lords context (for bonuses)
    end_dt = dt.datetime.fromisoformat(_date(jd1).replace("Z", "+00:00")) + dt.timedelta(days=1)
    fird = firdaria(s.utc, t.is_day, end_dt=end_dt)
    zr = {lot: zodiacal_releasing(s.utc, lots[lot], max_level=3, end_dt=end_dt) for lot in ("Fortune", "Spirit")}

    def age_at(jd):
        y, m, d, _ = revjul(jd)
        return y - birth.year - ((m, d) < (birth.month, birth.day))

    def lord_of_year(jd):
        return DOMICILE[(sign_of(t.asc) + age_at(jd)) % 12]

    def lords_at(jd) -> set:
        w = dt.datetime.fromisoformat(_date(jd).replace("Z", "+00:00"))
        lords = {lord_of_year(jd)}
        lords |= {p.ruler for p in fird if p.start <= w < p.end}
        lords |= {p.sub_ruler for p in fird if p.start <= w < p.end and p.sub_ruler}
        for lot in zr.values():
            for lvl in (1, 2):
                lords |= {p.ruler for p in lot.periods.get(lvl, []) if p.start <= w < p.end}
        return lords

    def target_weight(name, jd, why):
        w = SCORING["target"].get(name, 1.0)
        if name == asc_ruler:
            w += SCORING["bonus"]["asc_ruler"]
            why.append(f"{name} rules the Ascendant")
        if name == lord_of_year(jd):
            w += SCORING["bonus"]["lord_of_year"]
            why.append(f"{name} is lord of the year")
        if name == sect["sect_light"]:
            w += SCORING["bonus"]["sect_light"]
        return w

    # ---------------- transits / stations / ingresses (daily scan + bisection)
    movers = dict(MOVERS)
    if include_mars:
        movers["Mars"] = "mars"
    for mname, body in movers.items():
        step = 0.5 if mname == "Mars" else 1.0
        n_steps = int(np.floor((jd1 - (jd0 - step)) / step + 1e-12)) + 1
        jds = (jd0 - step) + np.arange(max(n_steps, 0), dtype=float) * step
        jds = jds[jds <= jd1 + 1e-12]
        if jds.size == 0:
            continue
        grid_lons, grid_spds = _lon_batch(jds, body, **lon_kw)

        prev_d, prev_speed, prev_sign = {}, None, None
        series: dict = {}
        brackets = []
        for idx in range(jds.size):
            jd = float(jds[idx])
            lon = float(grid_lons[idx])
            spd = float(grid_spds[idx])
            sg = sign_of(lon)
            if jd >= jd0:
                if prev_sign is not None and sg != prev_sign and mname != "North Node":
                    h = (sg - sign_of(t.asc)) % 12 + 1
                    sc = SCORING["fixed"]["ingress"] * SCORING["mover"][mname] / 3
                    ev.append(Event(_date(jd), "ingresses", f"{mname} enters {SIGNS[sg]} (natal H{h})",
                                    round(sc, 2), {"mover": mname, "sign": SIGNS[sg], "house": h,
                                                   "retrograde": spd < 0}))
                if prev_speed is not None and (prev_speed < 0) != (spd < 0) and mname != "North Node":
                    hits = [f"{p} {ASPECTS[a]}" for p, pl in natal.items() for a in ASPECTS
                            if abs(sep(lon, pl) - a) <= (2.0 * orb if a == 0 else orb)]
                    why = [f"station on natal {', '.join(hits)}"] if hits else []
                    sc = SCORING["fixed"]["station_on_point"] * (1 if hits else 0.25) * SCORING["mover"][mname] / 3
                    ev.append(Event(_date(jd), "stations",
                                    f"{mname} stations {'retrograde' if spd < 0 else 'direct'} at "
                                    f"{lon % 30:.1f}° {SIGNS[sg]}", round(sc, 2),
                                    {"mover": mname, "lon": lon, "natal_contacts": hits}, why))
            for tname, tl in natal.items():
                for ang, aname in ASPECTS.items():
                    for sgn in ((1,) if ang in (0, 180) else (1, -1)):
                        d = ((lon - tl - sgn * ang + 180) % 360) - 180
                        key = (tname, ang, sgn)
                        pd = prev_d.get(key)
                        if pd is not None and abs(d) < 5 and (pd < 0 <= d or pd > 0 >= d) and jd >= jd0:
                            brackets.append((key, tname, tl, ang, aname, sgn, jd - step, jd, pd < 0))
                        prev_d[key] = d
            prev_speed, prev_sign = spd, sg

        if brackets:
            lo = np.array([b[6] for b in brackets], dtype=float)
            hi = np.array([b[7] for b in brackets], dtype=float)
            tl_arr = np.array([b[2] for b in brackets], dtype=float)
            off_arr = np.array([b[5] * b[3] for b in brackets], dtype=float)
            pd_neg = np.array([b[8] for b in brackets], dtype=bool)
            for _ in range(20):
                mid = 0.5 * (lo + hi)
                mlons, _ = _lon_batch(mid, body, need_speed=False, **lon_kw)
                dm = ((mlons - tl_arr - off_arr + 180.0) % 360.0) - 180.0
                go_right = (dm < 0.0) == pd_neg
                lo = np.where(go_right, mid, lo)
                hi = np.where(go_right, hi, mid)
            exact_arr = 0.5 * (lo + hi)
            elons, espds = _lon_batch(exact_arr, body, **lon_kw)
            for b_i, (key, tname, tl, ang, aname, _sgn, _lo, _hi, _pd) in enumerate(brackets):
                exact = float(exact_arr[b_i])
                elon = float(elons[b_i])
                espd = float(espds[b_i])
                in_sign = ((sign_of(elon) - sign_of(tl)) % 12) in {
                    0: (0,), 60: (2, 10), 90: (3, 9), 120: (4, 8), 180: (6,)}[ang]
                why = []
                w = target_weight(tname, exact, why)
                sc = SCORING["mover"][mname] * w * SCORING["aspect"][aname]
                lords = lords_at(exact)
                for who in (mname, tname):
                    if who in lords:
                        sc *= SCORING["bonus"]["time_lord_multiplier"]
                        why.append(f"{who} is an active time lord")
                if not in_sign:
                    sc *= 0.5
                    why.append("out of sign (void by whole-sign rules)")
                event = Event(_date(exact), "transits",
                              f"{mname} {aname} natal {tname}"
                              + (" (R)" if espd < 0 else ""), round(sc, 2),
                              {"mover": mname, "aspect": aname, "target": tname,
                               "retrograde": espd < 0, "in_sign": in_sign,
                               "mover_house": (sign_of(elon) - sign_of(t.asc)) % 12 + 1}, why)
                series.setdefault(key, []).append((exact, event))
                ev.append(event)

        # number the passes of each series (1 of 3 ...)
        for _key, hits in series.items():
            if len(hits) > 1:
                hits.sort(key=lambda pair: pair[0])
                total = len(hits)
                for idx, (_ex, e) in enumerate(hits):
                    e.detail["pass"] = f"{idx + 1} of {total}"
                    e.title += f" [pass {idx + 1}/{total}]"

    # ---------------- eclipses
    c_orb = 3.0 * orb
    sq_orb = 1.5 * orb
    for ecl in find_eclipses(eph, jd0, jd1):
        tmax = ecl.jd_ut
        body = "sun" if ecl.kind == "solar" else "moon"
        lon = float(apparent.apparent(eph, body, ecl.jd_tt, precession=st.precession, mode=st.position, ayanamsa=ayan).lon)
        etype = ecl.etype
        hits, why, sc = [], [], SCORING["fixed"]["eclipse"]
        for p, pl in natal.items():
            dd = sep(lon, pl)
            if dd <= c_orb or abs(dd - 180) <= c_orb or abs(dd - 90) <= sq_orb:
                rel = "conj" if dd <= c_orb else "opp" if abs(dd - 180) <= c_orb else "square"
                hits.append(f"{rel} {p}")
                sc = max(sc, SCORING["fixed"]["eclipse_hit"] * SCORING["target"].get(p, 1) / 3)
        if hits:
            why.append("eclipse on natal " + ", ".join(hits))
        h = (sign_of(lon) - sign_of(t.asc)) % 12 + 1
        ev.append(Event(_date(tmax), "eclipses",
                        f"{etype} {ecl.kind} eclipse at {lon % 30:.1f}° {SIGNS[sign_of(lon)]} (natal H{h})",
                        round(sc, 2), {"type": etype, "lon": lon, "house": h, "contacts": hits}, why))

    # ---------------- profections
    y0 = int(revjul(jd0)[0])
    y1 = int(revjul(jd1)[0])
    for y in range(y0 - 1, y1 + 1):
        try:
            bd = birth.replace(year=y)
        except ValueError:
            bd = birth.replace(year=y, day=28)
        jd = _jd(bd)
        age = y - birth.year
        if age < 0:
            continue
        sg = (sign_of(t.asc) + age) % 12
        lord = DOMICILE[sg]
        if jd0 <= jd <= jd1:
            ev.append(Event(_date(jd), "profections",
                            f"profection year: age {age}, H{age % 12 + 1} {SIGNS[sg]}, lord of year {lord} "
                            f"(natal H{t.house(lord)})", SCORING["fixed"]["profection_year"],
                            {"age": age, "house": age % 12 + 1, "sign": SIGNS[sg], "lord": lord,
                             "planets_in_sign": [p for p in TRAD if sign_of(t.lon(p)) == sg]}))
        if monthly_profections:
            for mth in range(12):
                mjd = jd + mth * 30.4375
                if jd0 <= mjd <= jd1:
                    msg = (sg + mth) % 12
                    ev.append(Event(_date(mjd), "profections",
                                    f"profected month: {SIGNS[msg]}, lord {DOMICILE[msg]}",
                                    SCORING["fixed"]["profection_month"], {"sign": SIGNS[msg]}))

    # ---------------- firdaria & releasing
    def in_range(dtm):
        j = _jd(dtm)
        return jd0 <= j <= jd1

    for p in fird:
        if in_range(p.start):
            major = p.level == 1
            ev.append(Event(_date(_jd(p.start)), "firdaria",
                            f"firdaria {'major' if major else 'sub'} period: {p.ruler}"
                            + (f"/{p.sub_ruler}" if p.sub_ruler else "") + f" until {p.end.date()}",
                            SCORING["fixed"]["firdaria_major" if major else "firdaria_sub"],
                            {"level": p.level, "ruler": p.ruler, "sub_ruler": p.sub_ruler}))
    for lot, tl in zr.items():
        for lvl in (1, 2, 3):
            for p in tl.periods.get(lvl, []):
                if not in_range(p.start):
                    continue
                sc = SCORING["fixed"][f"zr_l{lvl}"]
                why = []
                ang = getattr(p, "angle_from_lot", None)
                if getattr(p, "is_angular", False):
                    sc += SCORING["fixed"]["zr_peak_bonus"] * (1.0 if ang == 10 else 0.5)
                    why.append(f"angular to the lot ({'10th: peak' if ang == 10 else f'{ang}th' if ang else 'angular'})")
                if getattr(p, "is_loosing_bond", False):
                    sc += SCORING["fixed"]["zr_loosing_bonus"]
                    why.append("loosing of the bond (major turning point)")
                ev.append(Event(_date(_jd(p.start)), "releasing",
                                f"ZR {lot} L{lvl}: {p.sign} ({p.ruler}) until {p.end.date()}", sc,
                                {"lot": lot, "level": lvl, "sign": p.sign, "ruler": p.ruler,
                                 "angle_from_lot": ang, "natal_house": (SIGNS.index(p.sign) - sign_of(t.asc)) % 12 + 1}, why))

    # ---------------- returns
    def find_return(body, target_lon, near_jd, speed):
        j = near_jd
        for _ in range(50):
            lon = _lon(j, body, need_speed=False, **lon_kw)[0]
            d = ((lon - target_lon + 180) % 360) - 180
            if abs(d) < 1e-7:
                break
            j -= d / speed
        return j

    def return_chart(jd, label):
        ang = core_angles(
            float(ut_to_tt(jd)),
            jd,
            location[0],
            location[1],
            precession=st.precession,
            ayanamsa=ayan,
            eph=eph,
        )
        asc, mc = ang["ASC"], ang["MC"]
        pl = {p: _lon(jd, b, need_speed=False, **lon_kw)[0] for p, b in (
            ("Sun", "sun"), ("Moon", "moon"), ("Mercury", "mercury"), ("Venus", "venus"),
            ("Mars", "mars"), ("Jupiter", "jupiter"), ("Saturn", "saturn"))}
        rh = {p: (sign_of(v) - sign_of(asc)) % 12 + 1 for p, v in pl.items()}
        return {"label": label, "asc": f"{asc % 30:.1f}° {SIGNS[sign_of(asc)]}",
                "asc_in_natal_house": (sign_of(asc) - sign_of(t.asc)) % 12 + 1,
                "mc": f"{mc % 30:.1f}° {SIGNS[sign_of(mc)]}",
                "angular_planets": [p for p, h in rh.items() if h in (1, 4, 7, 10)],
                "planets": {p: {"pos": f"{v % 30:.1f}° {SIGNS[sign_of(v)]}", "return_house": rh[p],
                                "natal_house": (sign_of(v) - sign_of(t.asc)) % 12 + 1} for p, v in pl.items()},
                "return_lord_of_asc": DOMICILE[sign_of(asc)]}

    nat_sun = natal["Sun"]
    seen_sr: list[float] = []
    for y in range(y0 - 1, y1 + 2):
        try:
            bd = birth.replace(year=y)
        except ValueError:
            bd = birth.replace(year=y, day=28)
        guess = _jd(bd)
        jr = find_return("sun", nat_sun, guess, 0.9856)
        if jd0 <= jr <= jd1 and not any(abs(jr - prev) < 100.0 for prev in seen_sr):
            seen_sr.append(jr)
            rc = return_chart(jr, f"solar return {y}")
            ev.append(Event(_date(jr), "returns",
                            f"solar return: ASC {rc['asc']} (natal H{rc['asc_in_natal_house']}), angular: "
                            f"{', '.join(rc['angular_planets']) or 'none'}", SCORING["fixed"]["solar_return"], rc))
    if lunar_returns:
        nat_moon = s.positions()["Moon"].lon
        j = jd0
        while j < jd1:
            jr = find_return("moon", nat_moon, j + 1, 13.2)
            if jr <= j:
                jr = find_return("moon", nat_moon, j + 14, 13.2)
            if jd0 <= jr <= jd1:
                rc = return_chart(jr, "lunar return")
                ev.append(Event(_date(jr), "returns", f"lunar return: ASC {rc['asc']}",
                                SCORING["fixed"]["lunar_return"], rc))
            j = jr + 20

    # ---------------- secondary progressions & solar arc
    njd = s.jd_ut
    n_prog = int(np.floor(jd1 - jd0 + 1e-12)) + 1
    j_grid = jd0 + np.arange(max(n_prog, 0), dtype=float)
    j_grid = j_grid[j_grid <= jd1 + 1e-12]
    if j_grid.size > 0:
        pj_grid = njd + (j_grid - njd) / 365.2422
        pm_arr, _ = _lon_batch(pj_grid, "moon", need_speed=False, **lon_kw)
        ps_arr, _ = _lon_batch(pj_grid, "sun", need_speed=False, **lon_kw)
    else:
        pm_arr = ps_arr = np.empty(0, dtype=float)
    prev = None
    for idx in range(j_grid.size):
        j = float(j_grid[idx])
        pm = float(pm_arr[idx])
        ps = float(ps_arr[idx])
        arc = (ps - natal["Sun"]) % 360
        if prev is not None:
            ppm, pps, parc = prev
            if sign_of(pm) != sign_of(ppm):
                h = (sign_of(pm) - sign_of(t.asc)) % 12 + 1
                ev.append(Event(_date(j), "progressions",
                                f"progressed Moon enters {SIGNS[sign_of(pm)]} (natal H{h}) for ~2.5 years",
                                SCORING["fixed"]["prog_moon_sign"], {"sign": SIGNS[sign_of(pm)], "house": h}))
            if sign_of(ps) != sign_of(pps):
                ev.append(Event(_date(j), "progressions", f"progressed Sun enters {SIGNS[sign_of(ps)]}",
                                SCORING["fixed"]["prog_sun_sign"], {"sign": SIGNS[sign_of(ps)]}))
            for tname, tl in natal.items():
                for ang, aname in ASPECTS.items():
                    for sgn in ((1,) if ang in (0, 180) else (1, -1)):
                        d0 = ((ppm - tl - sgn * ang + 180) % 360) - 180
                        d1 = ((pm - tl - sgn * ang + 180) % 360) - 180
                        if abs(d1) < 3 and (d0 < 0 <= d1 or d0 > 0 >= d1):
                            why = []
                            w = target_weight(tname, j, why)
                            ev.append(Event(_date(j), "progressions", f"progressed Moon {aname} natal {tname}",
                                            round(SCORING["fixed"]["prog_moon_aspect"] * w / 3 *
                                                  SCORING["aspect"][aname], 2),
                                            {"aspect": aname, "target": tname}, why))
                if tname in ("Sun", "Moon", "ASC", "MC") or tname == asc_ruler:
                    for p_src, base in natal.items():
                        if p_src in OUTER or p_src in ("Fortune", "Spirit"):
                            continue
                        for ang, aname in ((0, "conjunction"), (90, "square"), (180, "opposition")):
                            for sgn in ((1,) if ang in (0, 180) else (1, -1)):
                                a0 = (((base + parc) - tl - sgn * ang + 180) % 360) - 180
                                a1 = (((base + arc) - tl - sgn * ang + 180) % 360) - 180
                                if abs(a1) < 1 and (a0 < 0 <= a1 or a0 > 0 >= a1) and p_src != tname:
                                    ev.append(Event(_date(j), "solar_arc",
                                                    f"solar-arc {p_src} {aname} natal {tname}",
                                                    round(SCORING["fixed"]["solar_arc"] *
                                                          SCORING["aspect"][aname], 2),
                                                    {"directed": p_src, "aspect": aname, "target": tname,
                                                     "arc": round(arc, 3)}))
        prev = (pm, ps, arc)

    # ---------------- lunations
    if include_lunations:
        from horoskopos.lunations import lunations as _lunations
        for x in _lunations(s, start, end, location=location, orb=3.0 * orb, soft_orb=2.0 * orb):
            if x.eclipse:
                continue  # already reported as an eclipse event
            where = f"H{x.natal_house}" if x.axis is None else f"axis H{x.axis[0]}/H{x.axis[1]}"
            why = [f"{c['lunation_point']} {c['aspect']} natal {c['natal']} ({c['orb']}°)" for c in x.contacts[:3]]
            why += x.time_lord_links[:2]
            ev.append(Event(x.date, "lunations", f"{x.kind} at {x.moon} ({where})",
                            round(x.score * (1.0 if x.contacts else 0.4), 2), asdict(x), why))

    ev.sort(key=lambda e: e.date)
    return Forecast(s, ev, str(start), str(end), location)
