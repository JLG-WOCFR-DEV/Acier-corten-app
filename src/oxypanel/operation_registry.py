"""Worker operations declared one by one, each with what it is allowed to write.

A domain module declares its operations with `@operation(...)`: the function name is the operation name.
desktop/scripts/worker-operation-inventory.py reads these declarations without running them, so DOMAINS
and the policies stay literal. Operations not moved here yet are branches of desktop_worker.dispatch.
"""

from importlib import import_module

from .model import InputError

# What an operation may write. tests/test_operation_registry.py checks each one against real calls.
READS = "reads"  # nothing
DERIVES = "derives"  # proposals, previews and searches kept in DERIVED; the state of the project stays as it was
EXPORTS = "exports"  # a file at the place asked for; the project stays as it was
CHANGES = "changes"  # the project: it needs the state the person saw, and is written to the journal
POLICIES = (READS, DERIVES, EXPORTS, CHANGES)
# Folders of a project that hold only derived files.
DERIVED = ("proposals/*", "calculations/*", "recipes/*/evaluations/*")

DOMAINS = ("workshop_operations", "drawing_operations")

_handlers = {}
_policies = {}


def operation(*, writes):
    if writes not in POLICIES:
        raise ValueError(f"Unknown write policy: {writes!r}")

    def declare(handler):
        name = handler.__name__
        if name in _handlers:
            raise ValueError(f"Operation declared twice: {name}")
        _handlers[name], _policies[name] = handler, writes
        return handler

    return declare


def _load():
    for name in DOMAINS:
        import_module(f"{__package__}.{name}")


def registered_handler(name):
    """The function of a declared operation, or None."""
    _load()
    return _handlers.get(name)


def policies():
    """The write policy of every declared operation."""
    _load()
    return dict(_policies)


def changing_operations():
    return frozenset(name for name, writes in policies().items() if writes == CHANGES)


def required_value(request, key):
    if key not in request:
        raise InputError(f"{key} : champ requis", code="schema")
    return request[key]


def required_text(request, key):
    value = request.get(key)
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"{key} : texte requis", code="schema")
    return value
