from visualizer import create_3d_orbit_viewer


def test_3d_viewer_says_no_data_when_orbit_unmeasured():
    out = create_3d_orbit_viewer({"target": "X", "period_days": 3.0}, {})
    assert "veri yok" in out and "ölçülmedi" in out
    assert "<iframe" not in out


def test_3d_viewer_does_not_invent_star():
    transit = {"period_days": 3.0, "inclination_deg": 88.5, "impact_param_b": 0.3,
               "transit_depth_percent": 0.5, "semi_major_axis_au": 0.04}
    out = create_3d_orbit_viewer(transit, {})
    assert "5778" not in out and "ölçülmedi" in out
