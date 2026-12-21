import re

from intraday_trend_navigator.app.web import VIEWS, create_app


def test_browser_analysis_and_export(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATA_CONNECTOR", "sample")
    client = create_app().test_client()
    home = client.get("/")
    assert home.status_code == 200
    page = home.get_data(as_text=True)
    assert VIEWS["scenario"] == "Scenario"
    assert page.count('<option value="') == 25
    token = re.search(r'name="form_token" value="([^"]+)"', page).group(1)
    form = {"form_token": token, "chapter": "16", "symbol": "SPY", "custom_symbol": " qqq "}

    assert client.post("/analyze", data={**form, "form_token": "invalid"}).status_code == 403
    assert client.post("/analyze", data={**form, "chapter": "99"}).status_code == 400

    response = client.post("/analyze", data=form)
    assert response.status_code == 303
    run = response.headers["Location"]
    assert run.startswith("/runs/QQQ_")
    for view, label in VIEWS.items():
        response = client.get(run, query_string={"view": view})
        assert response.status_code == 200
        assert f'<h3 id="view-title">{label}' in response.get_data(as_text=True)
        if view == "scenario":
            assert "Recent drift and volatility" in response.get_data(as_text=True)

    chart = client.get(run + "/files/figures/figure_1_trend_map.png?inline=1")
    assert chart.status_code == 200
    assert chart.mimetype == "image/png"
    assert chart.get_data().startswith(b"\x89PNG")
    report = client.get(run + "/files/reports/QQQ_analysis_report.docx")
    assert report.status_code == 200
    assert report.headers["Content-Disposition"].startswith("attachment;")
    assert report.get_data().startswith(b"PK")
    assert client.get(run + "/files/reports/QQQ_analysis_report.md").status_code == 200
    assert client.get(run + "/files/../.env").status_code == 404
    assert client.get("/", headers={"Host": "other.example"}).status_code == 400
