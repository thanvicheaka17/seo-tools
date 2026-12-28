"""Entry point for Vercel and ``python main.py``; the application is in ``app/``."""

import uvicorn

from app.main import app

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=9000)
