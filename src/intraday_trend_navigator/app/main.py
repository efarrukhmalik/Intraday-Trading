from __future__ import annotations


def main() -> None:
    from intraday_trend_navigator.windows_form.main_window import TradingForecastApp

    app = TradingForecastApp()
    app.mainloop()
