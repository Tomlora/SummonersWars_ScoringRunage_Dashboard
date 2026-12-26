import asyncio
from unittest.mock import AsyncMock

import pytest

from server import ValidatePath


@pytest.mark.parametrize("path", [
    "/static/js/*.chunk.js", "/:443/.env", "/:27017", "/*/[slug]",
    "/static/js/(disabled):node_modules/util/util.js", "/bad\x00name",
])
def test_invalid_paths_never_reach_streamlit(path):
    downstream, receive, send = AsyncMock(), AsyncMock(), AsyncMock()
    scope = {"type": "http", "path": path, "method": "GET"}
    asyncio.run(ValidatePath(downstream)(scope, receive, send))
    downstream.assert_not_awaited()
    assert send.await_args_list[0].args[0]["status"] == 400


@pytest.mark.parametrize("scope", [
    {"type": "http", "path": "/optimisation_spd", "query_string": b"filter=*:42"},
    {"type": "http", "path": "/static/js/main.js"},
    {"type": "websocket", "path": "/_stcore/stream"},
    {"type": "lifespan"},
])
def test_normal_requests_pass_through(scope):
    downstream, receive, send = AsyncMock(), AsyncMock(), AsyncMock()
    asyncio.run(ValidatePath(downstream)(scope, receive, send))
    downstream.assert_awaited_once_with(scope, receive, send)
