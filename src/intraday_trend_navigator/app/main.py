from __future__ import annotations

import argparse
import sys
import webbrowser


def main() -> None:
    parser = argparse.ArgumentParser(description="Start AI Intraday Trend Navigator.")
    parser.add_argument("--port", type=int, default=8765, help="Local web port (default: 8765).")
    parser.add_argument("--no-browser", action="store_true", help="Start the server without opening a browser.")
    parser.add_argument("--desktop", action="store_true", help="Open the legacy Windows interface.")
    args = parser.parse_args()

    if args.desktop:
        if sys.platform != "win32":
            parser.error("--desktop requires Windows and Tkinter. Omit --desktop to use the web interface.")
        from intraday_trend_navigator.windows_form.main_window import TradingForecastApp

        TradingForecastApp().mainloop()
        return

    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")

    from werkzeug.serving import make_server

    from intraday_trend_navigator.app.web import create_app

    with make_server("127.0.0.1", args.port, create_app(), threaded=True) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"AI Intraday Trend Navigator is available at {url}", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        server.serve_forever()
