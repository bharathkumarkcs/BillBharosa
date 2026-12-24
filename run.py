"""Start BillBharosa on http://127.0.0.1:APP_PORT (default 8080).

Only on 127.0.0.1, because this version has no login (BRD 10.5).
"""

from __future__ import annotations

import uvicorn

from app.main import create_app
from core import config


def main() -> None:
    env = config.load_env()
    uvicorn.run(create_app(), host="127.0.0.1", port=env.app_port)


if __name__ == "__main__":
    config.use_env_file()
    main()
