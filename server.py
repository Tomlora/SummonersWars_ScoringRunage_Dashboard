"""HTTP entry point for the Streamlit dashboard."""
import re
from pathlib import Path

import streamlit as st
from starlette.middleware import Middleware
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send


class ValidatePath:
    # Streamlit tries a static file lookup even for unknown page routes.
    # Windows raises WinError 123 for these names instead of FileNotFoundError.
    invalid = re.compile(r'[\x00-\x1f<>:"\\|?*]')

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # ASGI has already decoded the path and separated the query string.
        if scope["type"] == "http" and self.invalid.search(scope["path"]):
            await PlainTextResponse("Bad Request", status_code=400)(scope, receive, send)
            return
        await self.app(scope, receive, send)


app = st.App(Path(__file__).with_name("scoring_runage.py"), middleware=[Middleware(ValidatePath)])
