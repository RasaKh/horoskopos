# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Comprehensive test suite for horoskopos-studio."""

from __future__ import annotations

import json
import re
import subprocess
import threading
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from horoskopos import Settings, Subject
from horoskopos_studio import (
    THEMES,
    chart_payload,
    render_biwheel_svg,
    render_html,
    render_natal_svg,
    render_synastry_svg,
    render_vedic_svg,
)
from horoskopos_studio.cli import main as cli_main
from horoskopos_studio.server import create_server


def _istanbul_subject(*, name: str = "Istanbul Sample") -> Subject:
    return Subject(
        1990,
        7,
        15,
        10,
        30,
        0,
        lat=41.0082,
        lon=28.9784,
        tz="Europe/Istanbul",
        name=name,
    )


def _assert_valid_svg_no_external_urls(svg_text: str) -> ET.Element:
    assert svg_text.startswith('<?xml version="1.0" encoding="UTF-8"?>')
    root = ET.fromstring(svg_text)
    assert root.tag == "{http://www.w3.org/2000/svg}svg"
    stripped = svg_text.replace('xmlns="http://www.w3.org/2000/svg"', "")
    lowered = stripped.lower()
    assert "http://" not in lowered
    assert "https://" not in lowered
    return root


def _extract_script_blocks(html_text: str) -> list[str]:
    return re.findall(r"<script>(.*?)</script>", html_text, flags=re.DOTALL)


# ---------------------------------------------------------------------------
# 1. chart_payload tests
# ---------------------------------------------------------------------------


def test_chart_payload_standard_natal_istanbul() -> None:
    subj = _istanbul_subject()
    payload = chart_payload(
        subj,
        transit_dt=datetime(2026, 6, 15, 12, 0, tzinfo=ZoneInfo("Europe/Istanbul")),
    )

    assert set(payload) >= {
        "meta",
        "positions",
        "angles",
        "houses",
        "traditional",
        "vedic",
        "transit",
        "options",
    }
    assert payload["meta"]["name"] == "Istanbul Sample"
    assert payload["meta"]["tz"] == "Europe/Istanbul"
    assert payload["houses"]["count"] == 12
    assert payload["houses"]["reversed"] is False
    assert payload["houses"]["is_gauquelin"] is False
    assert payload["houses"]["system_used"] == "P"
    assert payload["traditional"] is not None
    assert payload["vedic"] is not None
    assert "Sun" in payload["positions"]
    assert "Moon" in payload["positions"]
    assert "ASC" in payload["angles"]
    assert "MC" in payload["angles"]
    assert "keyframes" in payload["transit"]
    assert len(payload["transit"]["keyframes"]["daily"]) > 10
    assert len(payload["transit"]["keyframes"]["hourly"]) > 10


def test_chart_payload_sidereal_lahiri() -> None:
    trop_subj = _istanbul_subject()
    sid_subj = Subject(
        1990,
        7,
        15,
        10,
        30,
        0,
        lat=41.0082,
        lon=28.9784,
        tz="Europe/Istanbul",
        name="Istanbul Sidereal",
        settings=Settings(zodiac="sidereal", ayanamsa="LAHIRI"),
    )
    trop = chart_payload(trop_subj, include_vedic=False, include_keyframes=False, include_stars=False)
    sid = chart_payload(sid_subj, include_vedic=True, include_keyframes=False, include_stars=False)

    assert sid["meta"]["settings"]["zodiac"] == "sidereal"
    assert sid["meta"]["settings"]["ayanamsa"] == "LAHIRI"
    diff = (trop["positions"]["Sun"]["lon"] - sid["positions"]["Sun"]["lon"]) % 360.0
    assert 22.0 < diff < 25.0
    assert sid["vedic"] is not None


def test_chart_payload_polar_reversed_cusps() -> None:
    tromso = Subject(
        1990,
        7,
        15,
        0,
        30,
        0,
        lat=69.6492,
        lon=18.9553,
        tz="Europe/Oslo",
        name="Tromsø Campanus",
        settings=Settings(house_system="C"),
    )
    payload = chart_payload(tromso, include_vedic=False, include_keyframes=False, include_stars=False)

    assert payload["houses"]["reversed"] is True
    assert payload["houses"]["count"] == 12
    assert payload["houses"]["system_used"] == "C"


def test_chart_payload_gauquelin_36_sectors() -> None:
    subj = Subject(
        1990,
        7,
        15,
        10,
        30,
        0,
        lat=41.0082,
        lon=28.9784,
        tz="Europe/Istanbul",
        name="Gauquelin Sample",
        settings=Settings(house_system="G"),
    )
    payload = chart_payload(subj, include_vedic=False, include_keyframes=False, include_stars=False)

    assert payload["houses"]["is_gauquelin"] is True
    assert payload["houses"]["count"] == 36
    assert len(payload["houses"]["cusps"]) == 36


def test_chart_payload_heliocentric() -> None:
    helio = Subject(
        1990,
        7,
        15,
        10,
        30,
        0,
        lat=41.0082,
        lon=28.9784,
        tz="Europe/Istanbul",
        name="Heliocentric Sample",
        settings=Settings(perspective="heliocentric"),
    )
    payload = chart_payload(helio, include_vedic=True, include_keyframes=True, include_stars=True)

    assert payload["meta"]["settings"]["perspective"] == "heliocentric"
    assert payload["traditional"] is None
    assert payload["vedic"] is None
    assert "keyframes" in payload["transit"]
    assert "daily" in payload["transit"]["keyframes"]
    assert "hourly" in payload["transit"]["keyframes"]


# ---------------------------------------------------------------------------
# 2. SVG renderer tests across both themes + XML escaping + URL checks
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("theme", tuple(THEMES.keys()))
def test_svg_renderers_valid_xml_and_escaping(theme: str) -> None:
    tricky_name = 'Name <A&B> "Test"'
    subj = _istanbul_subject(name=tricky_name)
    transit_dt = datetime(2026, 6, 15, 12, 0, tzinfo=ZoneInfo("Europe/Istanbul"))

    natal_svg = render_natal_svg(subj, theme=theme)
    root_natal = _assert_valid_svg_no_external_urls(natal_svg)
    assert "&lt;A&amp;B&gt;" in natal_svg
    assert "&quot;Test&quot;" in natal_svg
    natal_texts = [el.text for el in root_natal.iter() if el.text]
    assert tricky_name in natal_texts

    biwheel_svg = render_biwheel_svg(subj, transit_dt=transit_dt, theme=theme)
    root_biwheel = _assert_valid_svg_no_external_urls(biwheel_svg)
    biwheel_texts = [el.text for el in root_biwheel.iter() if el.text]
    assert tricky_name in biwheel_texts

    partner_name = 'Partner <X&Y> "B"'
    partner = Subject(1992, 11, 3, 18, 15, 0, lat=51.5074, lon=-0.1278, tz="Europe/London", name=partner_name)
    synastry_svg = render_synastry_svg(subj, partner, theme=theme)
    root_synastry = _assert_valid_svg_no_external_urls(synastry_svg)
    assert 'id="synastry-inner-planets"' in synastry_svg
    assert 'id="synastry-outer-planets"' in synastry_svg
    assert 'id="synastry-aspects"' in synastry_svg
    assert "Synastry Biwheel" in synastry_svg
    synastry_texts = [el.text for el in root_synastry.iter() if el.text]
    assert tricky_name in synastry_texts
    assert any(partner_name in t for t in synastry_texts)

    for style in ("north", "south"):
        for divisional in ("d1", "d9"):
            vedic_svg = render_vedic_svg(subj, style=style, divisional=divisional, theme=theme)
            root_vedic = _assert_valid_svg_no_external_urls(vedic_svg)
            vedic_texts = [el.text for el in root_vedic.iter() if el.text]
            assert any(tricky_name in t for t in vedic_texts)


def test_svg_special_badges_polar_and_gauquelin() -> None:
    tromso = Subject(
        1990,
        7,
        15,
        0,
        30,
        0,
        lat=69.6492,
        lon=18.9553,
        tz="Europe/Oslo",
        name="Tromsø Polar",
        settings=Settings(house_system="C"),
    )
    polar_svg = render_natal_svg(tromso, theme="astrolabe")
    _assert_valid_svg_no_external_urls(polar_svg)
    assert "Polar reversed cusps" in polar_svg

    gauq = Subject(
        1990,
        7,
        15,
        10,
        30,
        0,
        lat=41.0082,
        lon=28.9784,
        tz="Europe/Istanbul",
        name="Gauquelin Wheel",
        settings=Settings(house_system="G"),
    )
    gauq_svg = render_natal_svg(gauq, theme="manuscript")
    _assert_valid_svg_no_external_urls(gauq_svg)
    assert "Gauquelin 36-sector" in gauq_svg


# ---------------------------------------------------------------------------
# 3. render_html offline export tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("theme", tuple(THEMES.keys()))
def test_render_html_offline_export(theme: str, tmp_path: Path) -> None:
    xss_name = "</script><script>alert(1)</script>"
    subj = _istanbul_subject(name=xss_name)
    html_doc = render_html(subj, theme=theme, server_mode=False)

    assert html_doc.startswith("<!DOCTYPE html>")
    assert f'data-theme="{theme}"' in html_doc
    assert "</html>" in html_doc

    # No external CDN references or unapproved http(s) URLs
    lowered = html_doc.lower()
    assert "<script src=" not in lowered
    assert '<link href="http' not in lowered
    assert "@import url(http" not in lowered
    stripped = html_doc.replace("http://www.w3.org/2000/svg", "")
    assert "http://" not in stripped.lower()
    assert "https://" not in stripped.lower()

    # Safe </script> escaping in both <title> and embedded JSON payload
    assert "</script><script>alert(1)</script>" not in html_doc
    assert r"<\/script><script>alert(1)<\/script>" in html_doc
    assert html_doc.count("</script>") == 2

    # Both theme CSS token sets present
    assert ':root[data-theme="astrolabe"]' in html_doc
    assert ':root[data-theme="manuscript"]' in html_doc

    # Transit scrubber UI & keyframes
    assert 'id="transit-slider"' in html_doc
    assert 'id="btn-play"' in html_doc
    assert 'id="sel-speed"' in html_doc
    assert 'id="transit-datetime"' in html_doc
    assert '"keyframes"' in html_doc
    assert '"daily"' in html_doc
    assert '"hourly"' in html_doc

    # Hellenistic & Vedic sections
    assert 'id="tab-hellenistic"' in html_doc
    assert 'id="tab-vedic"' in html_doc
    assert '"dignities"' in html_doc
    assert '"dashas"' in html_doc

    # Validate embedded JS syntax with node --check
    scripts = _extract_script_blocks(html_doc)
    assert len(scripts) == 2
    node_bin = Path("/usr/bin/node")
    if node_bin.exists():
        for idx, script_src in enumerate(scripts):
            js_file = tmp_path / f"studio_embed_{theme}_{idx}.js"
            js_file.write_text(script_src, encoding="utf-8")
            proc = subprocess.run(
                [str(node_bin), "--check", str(js_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, f"node --check failed for script {idx}: {proc.stderr}"


# ---------------------------------------------------------------------------
# 4. Live ThreadingHTTPServer integration test
# ---------------------------------------------------------------------------


def _http_request(
    url: str,
    *,
    method: str = "GET",
    json_body: dict[str, object] | None = None,
) -> tuple[int, str, bytes]:
    data = None
    headers: dict[str, str] = {}
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.headers.get("Content-Type", ""), err.read()


def test_live_server_endpoints_and_polar_400_recovery() -> None:
    server = create_server(host="127.0.0.1", port=0, initial_subject=_istanbul_subject(), theme="astrolabe")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"

        # GET /
        status, ctype, body = _http_request(f"{base}/")
        assert status == 200
        assert "text/html" in ctype
        html_text = body.decode("utf-8")
        assert "Horoskopos Studio" in html_text
        assert '"serverMode": true' in html_text

        # GET /api/options
        status, ctype, body = _http_request(f"{base}/api/options")
        assert status == 200
        assert "application/json" in ctype
        opts = json.loads(body.decode("utf-8"))
        assert "house_systems" in opts
        assert "themes" in opts
        assert set(opts["themes"]) == {"astrolabe", "manuscript"}

        # POST /api/chart
        status, _, body = _http_request(
            f"{base}/api/chart",
            method="POST",
            json_body={
                "name": "London Test",
                "date": "1995-03-21",
                "time": "14:15:00",
                "lat": 51.5074,
                "lon": -0.1278,
                "tz": "Europe/London",
                "house_system": "P",
            },
        )
        assert status == 200
        chart_json = json.loads(body.decode("utf-8"))
        assert chart_json["meta"]["name"] == "London Test"
        assert chart_json["houses"]["count"] == 12
        assert chart_json["traditional"] is not None
        assert chart_json["vedic"] is not None

        # POST /api/transit
        status, _, body = _http_request(
            f"{base}/api/transit",
            method="POST",
            json_body={"transit_iso": "2026-06-15T12:00:00+01:00"},
        )
        assert status == 200
        transit_json = json.loads(body.decode("utf-8"))
        assert "positions" in transit_json
        assert "aspects" in transit_json
        assert "Sun" in transit_json["positions"]

        # POST /api/svg
        status, ctype, body = _http_request(
            f"{base}/api/svg",
            method="POST",
            json_body={"view": "natal", "theme": "manuscript"},
        )
        assert status == 200
        assert "image/svg+xml" in ctype
        _assert_valid_svg_no_external_urls(body.decode("utf-8"))

        # POST /api/chart polar Placidus without fallback -> HTTP 400 JSON {"error": ...}
        status, ctype, body = _http_request(
            f"{base}/api/chart",
            method="POST",
            json_body={
                "name": "Tromsø Polar Fail",
                "date": "1990-07-15",
                "time": "10:30:00",
                "lat": 69.6492,
                "lon": 18.9553,
                "tz": "Europe/Oslo",
                "house_system": "P",
            },
        )
        assert status == 400
        assert "application/json" in ctype
        err_json = json.loads(body.decode("utf-8"))
        assert "error" in err_json
        assert isinstance(err_json["error"], str) and len(err_json["error"]) > 0

        # Server must remain healthy and return 200 on subsequent requests
        status, _, body = _http_request(f"{base}/api/options")
        assert status == 200
        status, _, body = _http_request(
            f"{base}/api/svg",
            method="POST",
            json_body={"view": "vedic_south", "divisional": "d9", "theme": "astrolabe"},
        )
        assert status == 200
        _assert_valid_svg_no_external_urls(body.decode("utf-8"))
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()


# ---------------------------------------------------------------------------
# 5. CLI smoke tests
# ---------------------------------------------------------------------------


def test_cli_smoke_svg_and_html(tmp_path: Path) -> None:
    natal_out = tmp_path / "natal.svg"
    rc = cli_main(
        [
            "svg",
            "--date",
            "1990-07-15",
            "--time",
            "10:30:00",
            "--lat",
            "41.0082",
            "--lon",
            "28.9784",
            "--tz",
            "Europe/Istanbul",
            "--name",
            "CLI Natal",
            "--view",
            "natal",
            "--theme",
            "astrolabe",
            "-o",
            str(natal_out),
        ]
    )
    assert rc == 0
    assert natal_out.is_file()
    _assert_valid_svg_no_external_urls(natal_out.read_text(encoding="utf-8"))

    vedic_out = tmp_path / "vedic_north_d9.svg"
    rc = cli_main(
        [
            "svg",
            "--date",
            "1990-07-15",
            "--time",
            "10:30:00",
            "--lat",
            "41.0082",
            "--lon",
            "28.9784",
            "--tz",
            "Europe/Istanbul",
            "--name",
            "CLI Vedic",
            "--view",
            "vedic-north",
            "--divisional",
            "d9",
            "--theme",
            "manuscript",
            "-o",
            str(vedic_out),
        ]
    )
    assert rc == 0
    assert vedic_out.is_file()
    _assert_valid_svg_no_external_urls(vedic_out.read_text(encoding="utf-8"))

    html_out = tmp_path / "studio.html"
    rc = cli_main(
        [
            "html",
            "--date",
            "1990-07-15",
            "--time",
            "10:30:00",
            "--lat",
            "41.0082",
            "--lon",
            "28.9784",
            "--tz",
            "Europe/Istanbul",
            "--name",
            "CLI Studio",
            "--theme",
            "manuscript",
            "-o",
            str(html_out),
        ]
    )
    assert rc == 0
    assert html_out.is_file()
    html_text = html_out.read_text(encoding="utf-8")
    assert html_text.startswith("<!DOCTYPE html>")
    assert "CLI Studio" in html_text
    assert 'data-theme="manuscript"' in html_text

    syn_out = tmp_path / "synastry.svg"
    rc = cli_main(
        [
            "svg",
            "--date",
            "1990-07-15",
            "--time",
            "10:30:00",
            "--lat",
            "41.0082",
            "--lon",
            "28.9784",
            "--tz",
            "Europe/Istanbul",
            "--name",
            "Alice",
            "--view",
            "synastry",
            "--date2",
            "1992-11-03",
            "--time2",
            "18:15:00",
            "--lat2",
            "51.5074",
            "--lon2",
            "-0.1278",
            "--tz2",
            "Europe/London",
            "--name2",
            "Bob",
            "--theme",
            "astrolabe",
            "-o",
            str(syn_out),
        ]
    )
    assert rc == 0
    assert syn_out.is_file()
    syn_svg_txt = syn_out.read_text(encoding="utf-8")
    _assert_valid_svg_no_external_urls(syn_svg_txt)
    assert "Alice" in syn_svg_txt and "Bob" in syn_svg_txt

    rc_missing = cli_main(["svg", "--date", "1990-07-15", "--view", "synastry"])
    assert rc_missing == 2
