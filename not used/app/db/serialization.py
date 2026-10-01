"""Column-only serialization for the existing widget configuration payload."""

from sqlalchemy import inspect


def column_values(instance) -> dict:
    return {prop.key: getattr(instance, prop.key) for prop in inspect(type(instance)).column_attrs}


def column_defaults(model) -> dict:
    # SQLAlchemy applies defaults at INSERT; the widget also needs defaults for
    # an unsaved UI configuration. Do not INSERT merely to render a response.
    result = {}
    for prop in inspect(model).column_attrs:
        default = prop.columns[0].default
        result[prop.key] = (
            (default.arg(None) if default.is_callable else default.arg)
            if default is not None
            else None
        )
    return result
