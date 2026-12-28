"""Start BillBharosa on http://127.0.0.1:APP_PORT (default 8080).

Only on 127.0.0.1, because this version has no login (BRD 10.5).
`python run.py --open` also opens the app in the browser once the server answers.
"""

from __future__ import annotations

import os
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn

from app.main import create_app
from core import config

WAIT_SECONDS = 30


def _open_when_ready(url: str) -> None:
    """Open the browser only after the server answers, so the first page never fails."""
    end = time.time() + WAIT_SECONDS
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=1)
            webbrowser.open(url)
            return
        except OSError:
            time.sleep(0.5)


def main() -> None:
    env = config.load_env()
    if "--open" in sys.argv[1:] and not os.environ.get("BB_NO_BROWSER"):
        url = f"http://127.0.0.1:{env.app_port}/"
        threading.Thread(target=_open_when_ready, args=(url,), daemon=True).start()
    uvicorn.run(create_app(), host="127.0.0.1", port=env.app_port)


if __name__ == "__main__":
    config.use_env_file()
    main()
