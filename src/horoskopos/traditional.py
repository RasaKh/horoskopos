# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Traditional (Hellenistic / medieval) chart doctrine on top of the core positions.

    from horoskopos import Subject
    from horoskopos.traditional import Traditional
    t = Traditional(Subject(...))
    t.aspects(mode="sign")      # whole-sign aspects + aversions (Hellenistic default)
    t.aspects(mode="degree")    # orb-based (moieties, or modern orbs), flags out-of-sign hits
    t.dignities(); t.solar_phase(); t.sect(); t.lots(); t.house_rulers(); t.receptions()
    t.testimonies(); t.enclosures(); t.dispositors()

Every rule here is a published doctrine with known variants. Where authors disagree
the variant used is named in the output, so an interpreter can say which rule it
is relying on. Houses here are always whole-sign; ``quadrant_house`` is also
reported when the Subject uses another system.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from functools import cached_property
import math

from horoskopos_core import ayanamsa as _ayanamsa, time as _time

from horoskopos._core import ephemeris

SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
         "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")
TRAD = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")
OUTER = ("Uranus", "Neptune", "Pluto")
BENEFICS, MALEFICS = ("Jupiter", "Venus"), ("Saturn", "Mars")

DOMICILE = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
            "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter")
MODERN_DOMICILE = {7: "Pluto", 10: "Uranus", 11: "Neptune"}  # Scorpio, Aquarius, Pisces co-rulers
EXALTATION = {"Sun": (0, 19), "Moon": (1, 3), "Mercury": (5, 15), "Venus": (11, 27),
              "Mars": (9, 28), "Jupiter": (3, 15), "Saturn": (6, 21)}  # sign index, degree
# Dorothean triplicity lords: (day, night, participating) per element (fire, earth, air, water)
TRIPLICITY = {0: ("Sun", "Jupiter", "Saturn"), 1: ("Venus", "Moon", "Mars"),
              2: ("Saturn", "Mercury", "Jupiter"), 3: ("Venus", "Mars", "Moon")}
# Egyptian bounds: (end degree, lord) per sign
BOUNDS = (
    ((6, "Jupiter"), (12, "Venus"), (20, "Mercury"), (25, "Mars"), (30, "Saturn")),
    ((8, "Venus"), (14, "Mercury"), (22, "Jupiter"), (27, "Saturn"), (30, "Mars")),
    ((6, "Mercury"), (12, "Jupiter"), (17, "Venus"), (24, "Mars"), (30, "Saturn")),
    ((7, "Mars"), (13, "Venus"), (19, "Mercury"), (26, "Jupiter"), (30, "Saturn")),
    ((6, "Jupiter"), (11, "Venus"), (18, "Saturn"), (24, "Mercury"), (30, "Mars")),
    ((7, "Mercury"), (17, "Venus"), (21, "Jupiter"), (28, "Mars"), (30, "Saturn")),
    ((6, "Saturn"), (14, "Mercury"), (21, "Jupiter"), (28, "Venus"), (30, "Mars")),
    ((7, "Mars"), (11, "Venus"), (19, "Mercury"), (24, "Jupiter"), (30, "Saturn")),
    ((12, "Jupiter"), (17, "Venus"), (21, "Mercury"), (26, "Saturn"), (30, "Mars")),
    ((7, "Mercury"), (14, "Jupiter"), (22, "Venus"), (26, "Saturn"), (30, "Mars")),
    ((7, "Mercury"), (13, "Venus"), (20, "Jupiter"), (25, "Mars"), (30, "Saturn")),
    ((12, "Venus"), (16, "Jupiter"), (19, "Mercury"), (28, "Mars"), (30, "Saturn")),
)
CHALDEAN = ("Saturn", "Jupiter", "Mars", "Sun", "Venus", "Mercury", "Moon")
JOYS = {"Mercury": 1, "Moon": 3, "Venus": 5, "Mars": 6, "Sun": 9, "Jupiter": 11, "Saturn": 12}
# Lilly's moieties (half-orbs)
MOIETY = {"Sun": 7.5, "Moon": 6.0, "Mercury": 3.5, "Venus": 3.5, "Mars": 3.75, "Jupiter": 4.5,
          "Saturn": 4.5, "Uranus": 2.5, "Neptune": 2.5, "Pluto": 2.5}
MODERN_ORB = {0: 8.0, 60: 5.0, 90: 7.0, 120: 7.0, 180: 8.0}
SIGN_ASPECT = {0: "conjunction", 2: "sextile", 3: "square", 4: "trine", 6: "opposition",
               8: "trine", 9: "square", 10: "sextile"}
ASPECT_ANGLE = {"conjunction": 0, "sextile": 60, "square": 90, "trine": 120, "opposition": 180}
DIURNAL = ("Sun", "Jupiter", "Saturn")
NOCTURNAL = ("Moon", "Venus", "Mars")
LILLY_SCORE = {"domicile": 5, "exaltation": 4, "triplicity": 3, "triplicity_secondary": 0,
               "bound": 2, "face": 1,
               "detriment": -5, "fall": -4, "peregrine": -5}


def sign_of(lon: float) -> int:
    return int((lon % 360) // 30)


def sep(a: float, b: float) -> float:
    """Shortest angular distance, 0..180."""
    return abs((a - b + 180) % 360 - 180)


def bound_lord(lon: float) -> str:
    d = lon % 30
    for end, lord in BOUNDS[sign_of(lon)]:
        if d < end:
            return lord
    return BOUNDS[sign_of(lon)][-1][1]


def face_lord(lon: float) -> str:
    decan = int((lon % 360) // 10)  # 0..35; Aries I = Mars
    return CHALDEAN[(decan + 2) % 7]


def domicile_lord(sign: int, modern: bool = False) -> str:
    return MODERN_DOMICILE.get(sign, DOMICILE[sign]) if modern else DOMICILE[sign]


@dataclass
class Aspect:
    a: str
    b: str
    mode: str                      # "sign" | "degree"
    kind: str                      # conjunction, sextile, square, trine, opposition
    orb: float                     # degrees from exact
    applying: bool | None
    within_orb: bool               # degree orb inside the moieties / modern orb
    out_of_sign: bool = False      # degree aspect whose signs don't aspect each other
    overcoming: str | None = None  # planet in the superior (9th/10th/11th-sign) position
    note: str = ""


class Traditional:
    def __init__(self, subject, include_outer: bool = False):
        self.s = subject
        self.include_outer = include_outer
        self._pos = subject.positions()

    # ------------------------------------------------------------ basics
    @cached_property
    def asc(self) -> float:
        return self.s.angles()["ASC"]

    @cached_property
    def mc(self) -> float:
        return self.s.angles()["MC"]

    def lon(self, name: str) -> float:
        if name == "ASC":
            return self.asc
        if name == "MC":
            return self.mc
        if name in self._pos:
            return self._pos[name].lon
        return self.lots()[name]

    def speed(self, name: str) -> float:
        return self._pos[name].speed if name in self._pos else 0.0

    def house(self, lon_or_name) -> int:
        """Whole-sign house."""
        lon = self.lon(lon_or_name) if isinstance(lon_or_name, str) else lon_or_name
        return (sign_of(lon) - sign_of(self.asc)) % 12 + 1

    def planets(self, outer: bool | None = None) -> tuple[str, ...]:
        outer = self.include_outer if outer is None else outer
        return TRAD + (OUTER if outer else ())

    # ------------------------------------------------------------ sect
    def _eq_above_horizon(self, ra_deg: float, dec_deg: float) -> bool:
        lst = float(_time.lst_rad(self.s.jd_tt, self.s.jd_ut, self.s.lon, precession=self.s.settings.precession))
        phi = math.radians(self.s.lat)
        ra = math.radians(ra_deg)
        dec = math.radians(dec_deg)
        sin_alt = math.sin(phi) * math.sin(dec) + math.cos(phi) * math.cos(dec) * math.cos(lst - ra)
        return sin_alt > 0.0

    @cached_property
    def is_day(self) -> bool:
        sun = self._pos["Sun"]
        return self._eq_above_horizon(sun.ra, sun.dec)

    def above_horizon(self, lon: float | str) -> bool:
        if isinstance(lon, str) and lon in self._pos:
            pos = self._pos[lon]
            return self._eq_above_horizon(pos.ra, pos.dec)
        lam_deg = float(lon)
        if self.s.settings.zodiac == "sidereal":
            lam_deg += float(
                _ayanamsa.ayanamsa_deg(
                    self.s.settings.ayanamsa,
                    self.s.jd_tt,
                    eph=ephemeris(),
                    precession=self.s.settings.precession,
                )
            )
        eps = float(_time.obliquity_rad(self.s.jd_tt, precession=self.s.settings.precession, true=True))
        lst = float(_time.lst_rad(self.s.jd_tt, self.s.jd_ut, self.s.lon, precession=self.s.settings.precession))
        phi = math.radians(self.s.lat)
        lam = math.radians(lam_deg)
        sin_alt = math.sin(phi) * math.sin(eps) * math.sin(lam) + math.cos(phi) * (
            math.cos(lst) * math.cos(lam) + math.sin(lst) * math.cos(eps) * math.sin(lam)
        )
        return sin_alt > 0.0

    def sect(self) -> dict:
        day = self.is_day
        mercury_oriental = self.solar_phase()["Mercury"]["oriental"]
        out = {
            "chart": "day" if day else "night",
            "sect_light": "Sun" if day else "Moon",
            "benefic_of_sect": "Jupiter" if day else "Venus",
            "benefic_contrary": "Venus" if day else "Jupiter",
            "malefic_of_sect": "Saturn" if day else "Mars",
            "malefic_contrary": "Mars" if day else "Saturn",
            "mercury_sect": "diurnal (oriental)" if mercury_oriental else "nocturnal (occidental)",
            "planets": {},
        }
        for p in TRAD:
            if p == "Mercury":
                diurnal = mercury_oriental
            else:
                diurnal = p in DIURNAL
            lon = self.lon(p)
            above = self._eq_above_horizon(self._pos[p].ra, self._pos[p].dec)
            # halb: diurnal planets above by day / below by night; nocturnal the reverse
            halb = (above == day) if diurnal else (above != day)
            masc_sign = sign_of(lon) % 2 == 0
            wants_masc = diurnal or p == "Mars"  # Mars: nocturnal but masculine
            hayz = halb and (masc_sign == wants_masc)
            out["planets"][p] = {"sect": "diurnal" if diurnal else "nocturnal",
                                 "of_chart_sect": diurnal == day,
                                 "above_horizon": above, "halb": halb, "hayz": hayz}
        return out

    # ------------------------------------------------------------ dignities
    def dignities(self, triplicity: str = "dorothean") -> dict:
        """Essential dignity per planet, Lilly scoring. triplicity: 'dorothean' (all three
        lords, by sect) or 'lilly' (Lilly/Ptolemy: day/night lords, water = Mars both)."""
        day = self.is_day
        out = {}
        for p in TRAD:
            lon = self.lon(p)
            sg, deg = sign_of(lon), lon % 30
            hits = []
            if DOMICILE[sg] == p:
                hits.append("domicile")
            ex = EXALTATION[p]
            if ex[0] == sg:
                hits.append("exaltation")
            d, n, part = TRIPLICITY[sg % 4]
            if triplicity == "lilly":
                if sg % 4 == 3:
                    if p == "Mars":
                        hits.append("triplicity")
                elif p == (d if day else n):
                    hits.append("triplicity")
            elif p == (d if day else n):
                hits.append("triplicity")
            elif p == part or p == (n if day else d):
                # Dorothean: the other two lords share the triplicity - not peregrine, no +3
                hits.append("triplicity_secondary")
            if bound_lord(lon) == p:
                hits.append("bound")
            if face_lord(lon) == p:
                hits.append("face")
            debil = []
            if DOMICILE[(sg + 6) % 12] == p:
                debil.append("detriment")
            if (ex[0] + 6) % 12 == sg:
                debil.append("fall")
            peregrine = not hits
            score = sum(LILLY_SCORE[h] for h in hits + debil) + (LILLY_SCORE["peregrine"] if peregrine else 0)
            out[p] = {"sign": SIGNS[sg], "degree": round(deg, 2), "dignities": hits,
                      "debilities": debil, "peregrine": peregrine, "lilly_score": score,
                      "domicile_lord": DOMICILE[sg], "exaltation_lord": next(
                          (k for k, v in EXALTATION.items() if v[0] == sg), None),
                      "triplicity_lords": (
                          {"day": "Mars", "night": "Mars", "participating": None}
                          if sg % 4 == 3
                          else {"day": d, "night": n, "participating": None}
                      )
                      if triplicity == "lilly"
                      else dict(zip(("day", "night", "participating"), TRIPLICITY[sg % 4])),
                      "bound_lord": bound_lord(lon), "face_lord": face_lord(lon),
                      "exaltation_degree_distance": round(abs(deg - ex[1]), 2) if ex[0] == sg else None}
        return out

    # ------------------------------------------------------------ solar phase
    def solar_phase(self) -> dict:
        sun = self._pos["Sun"]
        out = {}
        for p in TRAD[1:] + (OUTER if self.include_outer else ()):
            q = self._pos[p]
            elong = sep(q.lon, sun.lon)
            oriental = (sun.lon - q.lon) % 360 < 180  # rises before the Sun
            state = ("cazimi" if elong <= 17 / 60 else "combust" if elong <= 8.5
                     else "under the beams" if elong <= 15 else "free of the beams")
            # emerging/sinking within 7 days (linear speeds) - heliacal phase change
            future = sep(q.lon + 7 * q.speed, sun.lon + 7 * sun.speed)
            change = None
            if elong <= 15 < future:
                change = "emerging from the beams within 7 days (strengthening)"
            elif elong > 15 >= future:
                change = "sinking under the beams within 7 days (weakening)"
            entry = {"elongation": round(elong, 2), "state": state, "oriental": oriental,
                     "retrograde": q.retrograde, "phase_change_7d": change}
            if p == "Moon":
                entry["moon_phase"] = "waxing" if (q.lon - sun.lon) % 360 < 180 else "waning"
                entry["oriental"] = None  # the Moon is judged by phase, not orientality
            out[p] = entry
        return out

    # ------------------------------------------------------------ aspects
    def _applying(self, a: str, b: str, angle: float) -> bool | None:
        if a not in self._pos or b not in self._pos:
            return None
        la, lb, va, vb = self.lon(a), self.lon(b), self.speed(a), self.speed(b)
        v_rel = va - vb
        if v_rel == 0.0:
            return False
        diff = (la - lb) % 360.0
        if angle == 0.0:
            if abs(diff - 180.0) < 1e-12:
                return True
            err = ((diff + 180.0) % 360.0) - 180.0
            return (err * v_rel) < 0.0
        if angle == 180.0:
            if diff == 0.0:
                return True
            err = diff - 180.0
            return (err * v_rel) < 0.0
        if diff == 0.0 or diff == 180.0:
            return True
        target = angle if diff < 180.0 else (360.0 - angle)
        err = diff - target
        return (err * v_rel) < 0.0

    def _overcomer(self, a: str, b: str) -> str | None:
        d = (sign_of(self.lon(a)) - sign_of(self.lon(b))) % 12
        if d in (8, 9, 10):   # a is in the 9th/10th/11th sign from b
            return a
        if d in (2, 3, 4):
            return b
        return None

    def aspects(self, mode: str = "sign", orbs: str = "moiety", points=None,
                include_outer: bool | None = None) -> list[Aspect]:
        """mode='sign': every pair whose signs aspect (whole-sign), orb reported for intensity.
        mode='degree': pairs within orb ('moiety' = Lilly half-orbs summed, 'modern' = fixed
        orbs, +2 deg if a luminary). Degree hits across signs are flagged out_of_sign."""
        pts = list(points or (self.planets(include_outer) + ("ASC", "MC")))
        out = []
        for i, a in enumerate(pts):
            for b in pts[i + 1:]:
                if {a, b} == {"ASC", "MC"}:
                    continue
                la, lb = self.lon(a), self.lon(b)
                sd = (sign_of(lb) - sign_of(la)) % 12
                sign_kind = SIGN_ASPECT.get(sd)
                dist = sep(la, lb)
                deg_kind = min(ASPECT_ANGLE, key=lambda k: abs(dist - ASPECT_ANGLE[k]))
                deg_orb = abs(dist - ASPECT_ANGLE[deg_kind])
                if orbs == "moiety":
                    allowed = MOIETY.get(a, 2.5) + MOIETY.get(b, 2.5)
                else:
                    allowed = MODERN_ORB[ASPECT_ANGLE[deg_kind]] + (2 if {a, b} & {"Sun", "Moon"} else 0)
                if mode == "sign":
                    if sign_kind is None:
                        continue
                    orb = abs(dist - ASPECT_ANGLE[sign_kind])
                    out.append(Aspect(a, b, "sign", sign_kind, round(orb, 2),
                                      self._applying(a, b, ASPECT_ANGLE[sign_kind]),
                                      orb <= allowed, False, self._overcomer(a, b)))
                else:
                    if deg_orb > allowed:
                        continue
                    oos = sign_kind != deg_kind
                    out.append(Aspect(a, b, "degree", deg_kind, round(deg_orb, 2),
                                      self._applying(a, b, ASPECT_ANGLE[deg_kind]), True, oos,
                                      self._overcomer(a, b) if not oos else None,
                                      "signs do not aspect (traditionally void)" if oos else ""))
        return sorted(out, key=lambda x: x.orb)

    def aversions(self, points=None) -> list[tuple[str, str, str]]:
        """Pairs whose signs cannot see each other (2nd/6th/8th/12th relation)."""
        pts = list(points or (TRAD + ("ASC",)))
        out = []
        for i, a in enumerate(pts):
            for b in pts[i + 1:]:
                d = (sign_of(self.lon(b)) - sign_of(self.lon(a))) % 12
                if d in (1, 5, 7, 11):
                    out.append((a, b, {1: "adjacent", 11: "adjacent", 5: "6th/8th", 7: "6th/8th"}[d]))
        return out

    # ------------------------------------------------------------ testimony
    def testimonies(self) -> dict:
        """For each planet: how benefics and malefics touch it, and simplified
        bonification/maltreatment flags (Antiochus/Porphyry conditions, approximated):
        conjunction within 3 deg, sign-based opposition, being overcome by square,
        enclosure; plus the sect status of the malefic/benefic involved."""
        sect = self.sect()
        enc = self.enclosures()
        out = {}
        for p in TRAD:
            rows, malt, bon = [], [], []
            for q in TRAD:
                if q == p:
                    continue
                if q not in BENEFICS + MALEFICS:
                    continue
                d = (sign_of(self.lon(q)) - sign_of(self.lon(p))) % 12
                kind = SIGN_ASPECT.get(d)
                if kind is None:
                    continue
                orb = abs(sep(self.lon(p), self.lon(q)) - ASPECT_ANGLE[kind])
                over = self._overcomer(p, q) == q
                nature = "benefic" if q in BENEFICS else "malefic"
                of_sect = q in (sect["benefic_of_sect"], sect["malefic_of_sect"])
                rows.append({"from": q, "nature": nature, "of_sect": of_sect, "aspect": kind,
                             "orb": round(orb, 2), "overcomes_it": over})
                label = f"{q} {kind}" + (" (overcoming)" if over else "")
                if nature == "malefic":
                    if (kind == "conjunction" and orb <= 3) or kind == "opposition" or (kind == "square" and over):
                        malt.append(label)
                else:
                    # benefic help: bodily conjunction, overcoming square, or a trine/sextile;
                    # a benefic's opposition is a contrary contact, not bonification
                    if (kind == "conjunction" and orb <= 3) or (kind == "square" and over) or \
                            kind in ("trine", "sextile"):
                        bon.append(label)
            if enc.get(p) == "malefics":
                malt.append("enclosed by malefics")
            if enc.get(p) == "benefics":
                bon.append("enclosed by benefics")
            out[p] = {"contacts": rows, "maltreatment": malt, "bonification": bon}
        return out

    def enclosures(self, limit: float = 7.0) -> dict:
        """Besiegement: the nearest body or Ptolemaic ray on each side (within ``limit``
        degrees) both come from malefics (or both from benefics)."""
        out = {}
        for p in TRAD:
            lp = self.lon(p)
            before, after = (None, 999.0), (None, 999.0)
            for q in TRAD:
                if q == p:
                    continue
                for ang in (0, 60, 90, 120, 180, 240, 270, 300):
                    pt = (self.lon(q) + ang) % 360
                    if ang == 0 and sign_of(pt) != sign_of(lp):
                        continue
                    d = (pt - lp + 180) % 360 - 180
                    if 0 < d <= limit and d < after[1]:
                        after = (q, d)
                    if -limit <= d < 0 and -d < before[1]:
                        before = (q, -d)
            if before[0] and after[0]:
                if before[0] in MALEFICS and after[0] in MALEFICS:
                    out[p] = "malefics"
                elif before[0] in BENEFICS and after[0] in BENEFICS:
                    out[p] = "benefics"
        return out

    # ------------------------------------------------------------ lots
    def lots(self) -> dict[str, float]:
        """Seven Hermetic lots (Paulus Alexandrinus), reversed by night."""
        A = self.asc
        P = {p: self._pos[p].lon for p in TRAD}
        day = self.is_day

        def lot(x, y):  # day formula ASC + x - y; night reverses
            return (A + (x - y if day else y - x)) % 360

        fortune = lot(P["Moon"], P["Sun"])
        spirit = lot(P["Sun"], P["Moon"])
        return {
            "Fortune": fortune,
            "Spirit": spirit,
            "Eros": lot(P["Venus"], spirit),
            "Necessity": lot(fortune, P["Mercury"]),
            "Courage": lot(fortune, P["Mars"]),
            "Victory": lot(P["Jupiter"], spirit),
            "Nemesis": lot(fortune, P["Saturn"]),
        }

    # ------------------------------------------------------------ rulers & receptions
    def house_rulers(self) -> list[dict]:
        asc_sign = sign_of(self.asc)
        out = []
        for h in range(1, 13):
            sg = (asc_sign + h - 1) % 12
            lord = DOMICILE[sg]
            ll = self.lon(lord)
            rel = (sg - sign_of(ll)) % 12
            out.append({"house": h, "sign": SIGNS[sg], "lord": lord, "lord_in_house": self.house(ll),
                        "lord_in_sign": SIGNS[sign_of(ll)],
                        "lord_sees_house": SIGN_ASPECT.get(rel) is not None,
                        "modern_co_ruler": MODERN_DOMICILE.get(sg),
                        "occupants": [p for p in self.planets() if sign_of(self.lon(p)) == sg]})
        return out

    def receptions(self) -> list[dict]:
        """Mutual receptions (domicile/exaltation/mixed) and one-way reception between
        planets in aspect by sign (B receives A when A is in B's domicile or exaltation)."""
        out = []
        dig = {p: (DOMICILE[sign_of(self.lon(p))],
                   next((k for k, v in EXALTATION.items() if v[0] == sign_of(self.lon(p))), None)) for p in TRAD}
        for i, a in enumerate(TRAD):
            for b in TRAD[i + 1:]:
                a_in_b = [k for k, lord in zip(("domicile", "exaltation"), dig[a]) if lord == b]
                b_in_a = [k for k, lord in zip(("domicile", "exaltation"), dig[b]) if lord == a]
                d = (sign_of(self.lon(b)) - sign_of(self.lon(a))) % 12
                in_aspect = SIGN_ASPECT.get(d)
                if a_in_b and b_in_a:
                    out.append({"type": "mutual", "a": a, "b": b, "by": sorted(set(a_in_b + b_in_a)),
                                "in_aspect": in_aspect})
                else:
                    if a_in_b and in_aspect:
                        out.append({"type": "reception", "receiver": b, "received": a, "by": a_in_b,
                                    "in_aspect": in_aspect})
                    if b_in_a and in_aspect:
                        out.append({"type": "reception", "receiver": a, "received": b, "by": b_in_a,
                                    "in_aspect": in_aspect})
        return out

    def dispositors(self) -> dict:
        chains, finals = {}, set()
        for p in TRAD:
            chain, cur = [p], p
            while True:
                nxt = DOMICILE[sign_of(self.lon(cur))]
                if nxt == cur:
                    finals.add(cur)
                    break
                if nxt in chain:
                    chain.append(nxt)
                    break
                chain.append(nxt)
                cur = nxt
            chains[p] = chain
        loops = sorted({tuple(sorted(c[c.index(c[-1]):-1])) for c in chains.values()
                        if c[-1] in c[:-1] and len(c[c.index(c[-1]):-1]) > 1})
        return {"chains": chains, "final_dispositors": sorted(finals), "mutual_loops": [list(x) for x in loops]}

    def placements(self) -> dict:
        obl_deg = math.degrees(float(_time.obliquity_rad(self.s.jd_tt, precession=self.s.settings.precession, true=True)))
        out = {}
        for p in self.planets() + ("North Node", "South Node"):
            lon = self.lon(p)
            h = self.house(lon)
            out[p] = {"lon": round(lon, 4), "sign": SIGNS[sign_of(lon)], "degree": round(lon % 30, 2),
                      "house": h,
                      "quadrant_house": self.s.house_of(lon) if self.s.settings.house_system != "W" else None,
                      "angularity": ("angular" if h in (1, 4, 7, 10) else "succedent" if h in (2, 5, 8, 11)
                                     else "cadent"),
                      "averse_to_asc": h in (2, 6, 8, 12), "in_joy": JOYS.get(p) == h,
                      "retrograde": self._pos[p].retrograde if p in self._pos else False,
                      "speed": round(self._pos[p].speed, 4) if p in self._pos else None,
                      "declination": round(self._pos[p].dec, 2) if p in self._pos else None,
                      "out_of_bounds": abs(self._pos[p].dec) > obl_deg if p in self._pos else False}
        return out


def aspect_dict(a: Aspect) -> dict:
    return asdict(a)
