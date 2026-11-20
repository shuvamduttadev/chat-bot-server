from urllib.parse import urlparse


# Defense in depth: a browser cannot be trusted to provide its own origin.
# The iframe-serving page must enforce allowed_domains in Content-Security-Policy frame-ancestors.
def is_origin_allowed(parent_origin: str | None, allowed_domains: list[str], environment: str) -> bool:
    hostname: str | None = None
    if parent_origin:
        try:
            parsed = urlparse(parent_origin if "://" in parent_origin else f"//{parent_origin}")
            hostname = (parsed.hostname or "").lower().strip(".") or None
        except (TypeError, ValueError):
            hostname = None

    if environment.lower() == "development" and hostname in {"localhost", "127.0.0.1"}:
        return True
    if not allowed_domains:
        return environment.lower() == "development"
    if hostname is None:
        return environment.lower() == "development"

    for configured in allowed_domains:
        value = configured.strip().lower()
        if not value:
            continue
        try:
            parsed = urlparse(value if "://" in value else f"//{value}")
            allowed_host = (parsed.hostname or "").lower().strip(".")
        except (TypeError, ValueError):
            continue
        if not allowed_host:
            continue
        if allowed_host.startswith("*."):
            suffix = allowed_host[2:]
            if hostname.endswith("." + suffix):
                return True
        elif hostname == allowed_host:
            return True
    return False
