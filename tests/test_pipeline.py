"""End-to-end sanity tests for WearScribe's deterministic core (data,
geometry, rendering, INP generation, explanation) -- no LLM/API key
required. Run with: pytest tests/"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent.tools import explain_change, render_profile, update_tool_geometry, write_inp  # noqa: E402
from data.wear_dataset import WearRecord, get_dataset, load_wear_measurement  # noqa: E402
from geometry.tool_profile import ToolParameters, apply_flank_wear, build_sharp_profile  # noqa: E402


def test_dataset_has_16_cases():
    records = get_dataset()
    cases = set(r.case for r in records)
    assert len(cases) == 16


def test_load_wear_measurement_schema():
    rec = load_wear_measurement(1, 1)
    assert isinstance(rec, WearRecord)
    assert rec.VB >= 0
    assert rec.material in (1, 2)


def test_load_wear_measurement_invalid_raises():
    import pytest

    with pytest.raises(ValueError):
        load_wear_measurement(1, 9999)


def test_wear_increases_monotonically_within_case():
    records = sorted([r for r in get_dataset() if r.case == 1], key=lambda r: r.run)
    vbs = [r.VB for r in records]
    # allow small measurement noise, but overall trend must be increasing
    assert vbs[-1] > vbs[0]


def test_sharp_profile_has_zero_wear():
    profile = build_sharp_profile(ToolParameters())
    assert profile.vb_mm == 0.0
    assert profile.lost_area_mm2 == 0.0


def test_worn_profile_loses_area():
    params = ToolParameters()
    worn = apply_flank_wear(params, 0.3)
    assert worn.vb_mm == 0.3
    assert worn.lost_area_mm2 > 0


def test_more_wear_loses_more_area():
    params = ToolParameters()
    small = apply_flank_wear(params, 0.1)
    large = apply_flank_wear(params, 0.4)
    assert large.lost_area_mm2 > small.lost_area_mm2


def test_update_tool_geometry_tool():
    result = update_tool_geometry(vb_mm=0.25)
    assert result.wear_land_length_mm == 0.25
    assert 0 < result.lost_area_fraction < 1


def test_render_and_write_inp(tmp_path):
    result = update_tool_geometry(vb_mm=0.2)
    render_result = render_profile(result.profile, name="pytest_case")
    assert os.path.exists(render_result.png_path)
    assert os.path.exists(render_result.dxf_path)

    inp_result = write_inp(result.profile, name="pytest_case")
    assert os.path.exists(inp_result.inp_path)
    with open(inp_result.inp_path) as f:
        text = f.read()
    assert "*NODE" in text
    assert "*NSET" in text


def test_explain_change_mentions_vb():
    explanation = explain_change(vb_mm=0.35, lost_area_fraction=0.12, doc_mm=0.75, feed_mm_rev=0.5)
    assert "0.35" in explanation.narrative or "0.350" in explanation.narrative
