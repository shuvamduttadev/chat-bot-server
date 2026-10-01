"""Load tools and allowlisted resources from deploy-time MCP connections."""

import asyncio
import json

from langchain_mcp_adapters.client import MultiServerMCPClient

from app.core.config import MCP_SERVERS_JSON


def configured_servers() -> tuple[dict, dict]:
    servers = json.loads(MCP_SERVERS_JSON)
    if not isinstance(servers, dict) or len(servers) > 5:
        raise ValueError("MCP_SERVERS_JSON must contain at most five servers")
    connections: dict = {}
    resources: dict = {}
    for name, config in servers.items():
        if not isinstance(config, dict) or config.get("transport") != "streamable_http":
            raise ValueError("Only configured streamable_http MCP servers are supported")
        url = config.get("url", "")
        if not isinstance(url, str) or not url.startswith("https://"):
            raise ValueError("MCP server URLs must use HTTPS")
        headers = config.get("headers", {})
        if not isinstance(headers, dict) or any(
            not isinstance(key, str) or not isinstance(value, str) for key, value in headers.items()
        ):
            raise ValueError("MCP headers must be string pairs")
        uris = config.get("resources", [])
        if (
            not isinstance(uris, list)
            or len(uris) > 5
            or not all(isinstance(uri, str) for uri in uris)
        ):
            raise ValueError("MCP resources must be a list of at most five URIs")
        connections[name] = {"transport": "streamable_http", "url": url, "headers": headers}
        resources[name] = uris
    return connections, resources


async def load_tools_and_resources() -> tuple[list, str]:
    connections, resources = configured_servers()
    if not connections:
        return [], ""
    client = MultiServerMCPClient(connections)
    tools = await asyncio.wait_for(client.get_tools(), timeout=15)
    if len(tools) > 20:
        raise ValueError("Too many MCP tools")
    sections = []
    for name, uris in resources.items():
        if not uris:
            continue
        blobs = await asyncio.wait_for(client.get_resources(name, uris=uris), timeout=15)
        for blob in blobs[:5]:
            sections.append(f"Resource {blob.source}:\n{blob.as_string()[:4000]}")
    return tools, "\n\n".join(sections)[:12000]
