"""Worker operations declared one by one, each with what it is allowed to write.

A domain module declares its operations with `@operation(...)`: the function name is the operation name.
desktop/scripts/worker-operation-inventory.py reads these declarations without running them, so DOMAINS
and the policies stay literal. desktop_worker.dispatch has no branch of its own.
"""

from importlib import import_module

from .model import InputError

# What an operation may write. tests/test_operation_registry.py checks each one against real calls.
READS = "reads"  # nothing
DERIVES = "derives"  # proposals, previews and searches kept in DERIVED; the state of the project stays as it was
EXPORTS = "exports"  # a file at the place asked for; the project stays as it was
KEEPS = "keeps"  # an entry of the composition library; no project changes
CREATES = "creates"  # a new project, whose creation can be resumed; no other project changes
COPIES = "copies"  # the same, from a project that must be in the state the person saw
CHANGES = "changes"  # the project: it needs the state the person saw, and is written to the journal
RECOVERS = "recovers"  # an interrupted or damaged project, under conditions of its own: its state cannot be trusted
POLICIES = (READS, DERIVES, EXPORTS, KEEPS, CREATES, COPIES, CHANGES, RECOVERS)
# Folders of a project that hold only derived files.
DERIVED = ("proposals/*", "import-candidates/*", "calculations/*", "recipes/*/evaluations/*")

DOMAINS = (
    "workshop_operations",
    "drawing_operations",
    "project_operations",
    "source_operations",
    "composition_operations",
    "comparison_operations",
    "calculation_operations",
    "thickness_operations",
    "dossier_operations",
    "review_operations",
    "recovery_operations",
)

_handlers = {}
_policies = {}
_silent = set()


def operation(*, writes, announced=True):
    if writes not in POLICIES:
        raise ValueError(f"Unknown write policy: {writes!r}")

    def declare(handler):
        name = handler.__name__
        if name in _handlers:
            raise ValueError(f"Operation declared twice: {name}")
        _handlers[name], _policies[name] = handler, writes
        if not announced:
            _silent.add(name)
        return handler

    return declare


def _load():
    for name in DOMAINS:
        import_module(f"{__package__}.{name}")


def registered_handler(name):
    """The function of a declared operation, or None."""
    _load()
    return _handlers.get(name)


def is_announced(name):
    """Whether the worker says it starts the operation. An unknown one is announced, then refused."""
    _load()
    return name not in _silent


def policies():
    """The write policy of every declared operation."""
    _load()
    return dict(_policies)


def _with(*wanted):
    return frozenset(name for name, writes in policies().items() if writes in wanted)


def state_operations():
    """Those that need the state of the project the person saw."""
    return _with(COPIES, CHANGES)


def creating_operations():
    """Those that make a project, kept by a creation receipt."""
    return _with(CREATES, COPIES)


def required_value(request, key):
    if key not in request:
        raise InputError(f"{key} : champ requis", code="schema")
    return request[key]


def required_text(request, key):
    value = request.get(key)
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"{key} : texte requis", code="schema")
    return value
