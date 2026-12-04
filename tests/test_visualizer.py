from visualizer import create_interactive_transit_plot


def test_missing_photometry_is_not_fabricated():
    fig = create_interactive_transit_plot({"target": "X", "snr": 30, "transit_depth_percent": 0.5,
                                           "transit_duration_hours": 3.0})
    telescope = [tr for tr in fig.data if tr.name == "Teleskop Fotometrisi"]
    assert all(tr.x is None or len(tr.x) == 0 for tr in telescope)
    texts = " ".join(a.text or "" for a in fig.layout.annotations)
    assert "veri yok" in texts.lower()
