import httpx
from starlette.testclient import TestClient

from llm_guard_proxy.clients.upstream import OpenAICompatibleClient
from llm_guard_proxy.main import create_app


async def test_requests_keep_base_path_and_auth_header() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": None})
        return httpx.Response(200, json={"choices": []})

    client = OpenAICompatibleClient(
        "http://upstream.test/api/", api_key="test-key", transport=httpx.MockTransport(handler),
    )
    assert await client.models() == {"data": []}
    await client.chat_completions({"model": "m", "messages": []})
    await client.aclose()

    assert [str(request.url) for request in seen] == [
        "http://upstream.test/api/v1/models",
        "http://upstream.test/api/v1/chat/completions",
    ]
    assert all(request.headers["authorization"] == "Bearer test-key" for request in seen)


def test_app_closes_shared_upstream_client_on_shutdown() -> None:
    with TestClient(create_app()) as test_client:
        upstream = test_client.app.state.upstream
        assert not upstream._client.is_closed

    assert upstream._client.is_closed
