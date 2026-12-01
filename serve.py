"""Production server (Waitress). Put an HTTPS reverse proxy in front of it."""
import logging
import os

from waitress import serve

from app import app

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    serve(
        app,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        threads=8,
    )
