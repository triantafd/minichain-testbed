"""FastAPI application factory for MiniChain node."""

from __future__ import annotations

import sys

import uvicorn
from fastapi import FastAPI

from minichain.app.api.routes import router


def create_app() -> FastAPI:
    app = FastAPI(
        title="MiniChain Node",
        description="A modular blockchain testbed — node API",
        version="0.1.0",
    )
    app.include_router(router)
    return app


app = create_app()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    uvicorn.run("minichain.app.api.main:app", host="0.0.0.0", port=port, reload=True)
