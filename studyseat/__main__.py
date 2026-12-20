"""Serve StudySeat locally or as the Compose application process."""

import argparse
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

import uvicorn

from . import database
from .request_log import logger


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", action="store_true", help="Initialize the schema and log to stdout.")
    args = parser.parse_args()
    if args.container:
        database.initialize()
        if path := os.getenv("STUDYSEAT_LOG_FILE"):
            logger.addHandler(RotatingFileHandler(path, maxBytes=5_000_000, backupCount=2, encoding="utf-8"))
        host = "0.0.0.0"
    else:
        host = "127.0.0.1"
        output = Path(__file__).resolve().parents[1] / "output"
        output.mkdir(exist_ok=True)
        logger.addHandler(logging.FileHandler(output / "studyseat.jsonl", encoding="utf-8"))

    # The application emits its own structured events without URL query strings.
    uvicorn.run("studyseat.main:app", host=host, port=8000, access_log=False)
