# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Public-domain Hipparcos / SIMBAD ICRS J2000 star catalog & apparent positions."""
from __future__ import annotations

import numpy as np

from . import apparent as _apparent


def _entry(
    hip: int | None,
    simbad_id: str,
    ra_deg: float,
    dec_deg: float,
    pm_ra_mas_yr: float,
    pm_dec_mas_yr: float,
    parallax_mas: float,
    mag: float | None,
    epoch_jd: float = 2451545.0,
) -> dict[str, object]:
    return {
        "hip": hip,
        "simbad_id": simbad_id,
        "ra_deg": ra_deg,
        "dec_deg": dec_deg,
        "pm_ra_mas_yr": pm_ra_mas_yr,
        "pm_dec_mas_yr": pm_dec_mas_yr,
        "parallax_mas": parallax_mas,
        "epoch_jd": epoch_jd,
        "mag": mag,
    }


# 40 traditional fixed stars + 3 ayanamsa anchor objects (Revati, Pushya, Galactic Center).
# Astrometry from ESA Hipparcos (1997) / van Leeuwen (2007) / Gaia EDR3 / SIMBAD ICRS J2000.0.
STAR_CATALOG: dict[str, dict[str, object]] = {
    "Aldebaran": _entry(21421, "* alf Tau", 68.9801627900, 16.5093023508, 63.450, -188.940, 48.9400, 0.86),
    "Regulus": _entry(49669, "* alf Leo", 152.0929624383, 11.9672087761, -248.730, 5.590, 41.1300, 1.40),
    "Antares": _entry(80763, "* alf Sco", 247.3519154198, -26.4320026120, -12.110, -23.300, 5.8900, 0.91),
    "Fomalhaut": _entry(113368, "* alf PsA", 344.4126927212, -29.6222370334, 328.950, -164.670, 129.8100, 1.16),
    "Algol": _entry(14576, "* bet Per", 47.0422185562, 40.9556466703, 2.990, -1.660, 36.2700, 2.12),
    "Alcyone": _entry(17702, "* eta Tau", 56.8711523037, 24.1051356519, 19.340, -43.670, 8.0900, 2.87),
    "Spica": _entry(65474, "* alf Vir", 201.2982473616, -11.1613194851, -42.350, -30.670, 13.0600, 0.97),
    "Arcturus": _entry(69673, "* alf Boo", 213.9153002949, 19.1824091615, -1093.390, -2000.060, 88.8300, -0.05),
    "Sirius": _entry(32349, "* alf CMa", 101.2871553333, -16.7161158611, -546.010, -1223.070, 379.2100, -1.46),
    "Vega": _entry(91262, "* alf Lyr", 279.2347347870, 38.7836889562, 200.940, 286.230, 130.2300, 0.03),
    "Capella": _entry(24608, "* alf Aur", 79.1723279443, 45.9979914698, 75.250, -426.890, 76.2000, 0.08),
    "Pollux": _entry(37826, "* bet Gem", 116.3289577744, 28.0261988901, -626.550, -45.800, 96.5400, 1.14),
    "Castor": _entry(36850, "* alf Gem", 113.6494716398, 31.8882822165, -191.450, -145.190, 64.1200, 1.58),
    "Procyon": _entry(37279, "* alf CMi", 114.8254979080, 5.2249875571, -714.590, -1036.800, 284.5600, 0.37),
    "Betelgeuse": _entry(27989, "* alf Ori", 88.7929389908, 7.4070639953, 27.540, 11.300, 6.5500, 0.42),
    "Rigel": _entry(24436, "* bet Ori", 78.6344670669, -8.2016383647, 1.310, 0.500, 3.7800, 0.13),
    "Bellatrix": _entry(25336, "* gam Ori", 81.2827635565, 6.3497032644, -8.110, -12.880, 12.9200, 1.64),
    "Deneb Algedi": _entry(107556, "* del Cap", 326.7601843313, -16.1272870853, 261.700, -296.700, 84.2700, 2.83),
    "Achernar": _entry(7588, "* alf Eri", 24.4285228333, -57.2367528056, 87.000, -38.240, 23.3900, 0.46),
    "Canopus": _entry(30438, "* alf Car", 95.9879578292, -52.6956613839, 19.930, 23.240, 10.5500, -0.74),
    "Zuben Elgenubi": _entry(72622, "* alf02 Lib", 222.7196378916, -16.0417765198, -105.680, -68.400, 43.0300, 2.75),
    "Zuben Eschamali": _entry(74785, "* bet Lib", 229.2517242491, -9.3829144103, -98.100, -19.650, 17.6200, 2.62),
    "Vindemiatrix": _entry(63608, "* eps Vir", 195.5441542302, 10.9591487217, -273.793, 19.804, 30.2110, 2.79),
    "Algorab": _entry(60965, "* del Crv", 187.4660631842, -16.5154312617, -209.276, -139.184, 38.0600, 2.94),
    "Scheat": _entry(113881, "* bet Peg", 345.9435727452, 28.0827871246, 187.650, 136.930, 16.6400, 2.42),
    "Markab": _entry(113963, "* alf Peg", 346.1902226914, 15.2052671479, 60.400, -41.300, 24.4600, 2.48),
    "Alphecca": _entry(76267, "* alf CrB", 233.6719520340, 26.7146850000, 118.927, -87.711, 42.2408, 2.24),
    "Denebola": _entry(57632, "* bet Leo", 177.2649097559, 14.5720580648, -497.680, -114.670, 90.9100, 2.13),
    "Altair": _entry(97649, "* alf Aql", 297.6958272964, 8.8683211964, 536.230, 385.290, 194.9500, 0.76),
    "Deneb Adige": _entry(102098, "* alf Cyg", 310.3579797531, 45.2803388065, 2.010, 1.850, 2.3100, 1.25),
    "Hamal": _entry(9884, "* alf Ari", 31.7933570996, 23.4624175502, 188.550, -148.080, 49.5600, 2.01),
    "Menkar": _entry(14135, "* alf Cet", 45.5698878033, 4.0897387718, -10.410, -76.850, 13.0900, 2.53),
    "Alphard": _entry(46390, "* alf Hya", 141.8968445959, -8.6585995317, -15.230, 34.370, 18.0900, 1.97),
    "Acrux": _entry(60718, "* alf Cru", 186.6495634012, -63.0990928579, -35.830, -14.860, 10.1300, 0.77),
    "Rasalhague": _entry(86032, "* alf Oph", 263.7336227203, 12.5600373917, 108.070, -221.570, 67.1300, 2.07),
    "Ras Algethi": _entry(84345, "* alf Her", 258.6619090920, 14.3903406101, -7.320, 36.070, 9.0700, 2.78),
    "Facies": _entry(None, "M  22", 279.09975000, -23.90475000, 9.8200, -5.5400, 0.3060, 5.10),
    "Aculeus": _entry(None, "NGC  6405", 265.06916667, -32.24194444, -1.3662, -5.8063, 2.1626, 4.20),
    "Acumen": _entry(None, "NGC  6475", 268.44708333, -34.84111111, 3.0722, -5.3157, 3.5704, 3.30),
    "Sadalsuud": _entry(106278, "* bet Aqr", 322.8897169835, -5.5711748281, 19.214, -8.163, 5.9728, 2.89),
    "Revati": _entry(5737, "* zet Psc A", 18.4328583432, 7.5753599374, 142.693, -53.051, 24.4595, 5.19),
    "Pushya": _entry(42911, "* del Cnc", 131.1712465877, 18.1543080691, -18.435, -227.813, 23.8271, 3.94),
    "Galactic Center": _entry(None, "NAME Sgr A*", 266.4168166250, -29.0078249722, 0.00, 0.00, 0.00, None),
}

FIXED_STAR_NAMES: tuple[str, ...] = tuple(list(STAR_CATALOG)[:40])


def _compact_key(text: str) -> str:
    return "".join(ch for ch in text.strip().lower() if ch.isalnum() or ch == "*")


STAR_ALIASES: dict[str, str] = {
    "deneb": "Deneb Adige",
    "zubenelgenubi": "Zuben Elgenubi",
    "zubeneschamali": "Zuben Eschamali",
    "m22": "Facies",
    "ngc6656": "Facies",
    "m6": "Aculeus",
    "ngc6405": "Aculeus",
    "m7": "Acumen",
    "ngc6475": "Acumen",
    "sgra*": "Galactic Center",
    "namesgra*": "Galactic Center",
    "galacticcentersgra*": "Galactic Center",
    "galacticcentre": "Galactic Center",
    "galacticcentresgra*": "Galactic Center",
    "revatizetapsca": "Revati",
    "zetapsca": "Revati",
    "zetapisciuma": "Revati",
    "zetapiscium": "Revati",
    "zetpsca": "Revati",
    "deltacancri": "Pushya",
    "deltacnc": "Pushya",
    "delcnc": "Pushya",
    "asellusaustralis": "Pushya",
    "chitra": "Spica",
    "citra": "Spica",
    "alphavirginis": "Spica",
    "alphavir": "Spica",
    "rohini": "Aldebaran",
    "alphatauri": "Aldebaran",
    "alphatau": "Aldebaran",
    "rasalgethi": "Ras Algethi",
    "rasalhague": "Rasalhague",
    "denebalgedi": "Deneb Algedi",
}

_LOOKUP: dict[str, str] = {}
for _canon, _info in STAR_CATALOG.items():
    _LOOKUP[_compact_key(_canon)] = _canon
    _LOOKUP[_compact_key(str(_info["simbad_id"]))] = _canon
    if _info["hip"] is not None:
        _LOOKUP[f"hip{_info['hip']}"] = _canon
for _alias, _canon in STAR_ALIASES.items():
    _LOOKUP[_compact_key(_alias)] = _canon


def resolve_star(name: str) -> tuple[str, dict[str, object]]:
    """Resolve a star name or alias (case-insensitive) to `(canonical_name, entry)`."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"star name must be a non-empty string, not {name!r}")
    canon = _LOOKUP.get(_compact_key(name))
    if canon is None:
        raise ValueError(f"unknown star {name!r}")
    return canon, STAR_CATALOG[canon]


def star_position(
    eph,
    name: str,
    tt,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
    ayanamsa=None,
    deflection: bool = True,
    aberration: bool = True,
    _anchors=None,
) -> _apparent.Apparent:
    """Compute the apparent geocentric position of a catalog star at TT Julian date(s)."""
    _, entry = resolve_star(name)
    scalar = np.ndim(tt) == 0
    tt_arr = np.atleast_1d(np.asarray(tt, float))
    pos = _apparent.apparent_star(
        eph,
        float(entry["ra_deg"]),
        float(entry["dec_deg"]),
        tt_arr,
        pm_ra_mas_yr=float(entry["pm_ra_mas_yr"]),
        pm_dec_mas_yr=float(entry["pm_dec_mas_yr"]),
        parallax_mas=float(entry["parallax_mas"]),
        epoch_jd=float(entry["epoch_jd"]),
        precession=precession,
        nutation=nutation,
        deflection=deflection,
        aberration=aberration,
        _anchors=_anchors,
    )
    ayan_deg = _apparent._resolve_ayanamsa(
        eph, ayanamsa, tt_arr, precession, nutation, deflection, aberration, _anchors
    )
    lon = pos.lon if ayan_deg is None else (pos.lon - ayan_deg) % 360.0
    if scalar:
        return _apparent.Apparent(*(float(a[0]) for a in (lon, pos.lat, pos.dist, pos.ra, pos.dec)))
    return _apparent.Apparent(lon, pos.lat, pos.dist, pos.ra, pos.dec)
