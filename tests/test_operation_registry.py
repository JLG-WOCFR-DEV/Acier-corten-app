"""Roadmap L1: a worker operation says what it may write, and real calls agree with it."""

import importlib.util
from fnmatch import fnmatch
import os
from pathlib import Path

import pytest

from oxypanel import composition_library, operation_registry as registry
from oxypanel.worker_execution import MUTATIONS

ROOT = Path(__file__).resolve().parents[1]


def script(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / f"desktop/scripts/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


inventory = script("worker-operation-inventory")


def test_the_inventory_read_without_running_is_the_one_that_runs():
    _, declared = inventory.inventory(ROOT / "src/oxypanel/desktop_worker.py")
    assert declared == registry.policies()
    assert MUTATIONS == {name for name, writes in declared.items() if writes in (registry.CHANGES, registry.COPIES)}


def test_a_new_operation_is_declared_not_branched():
    branches, _ = inventory.inventory(ROOT / "src/oxypanel/desktop_worker.py")
    assert branches == [], "declare the new operation in a domain module instead"


def files(folder):
    found = {}
    for directory, _, names in os.walk(folder):
        # Gmsh's toolkit and ezdxf keep their own files in the home folder: no operation decides it.
        if directory.endswith(("/Library/Preferences/fltk.org", "/.cache/ezdxf")):
            continue
        for name in names:
            path = os.path.join(directory, name)
            state = os.lstat(path)
            found[path] = (state.st_ino, state.st_mtime_ns, state.st_size)
    return found


def at(place, path):
    return path == place or path.startswith(place + os.sep)


def derived(project, path):
    return at(project, path) and any(fnmatch(path[len(project) + 1 :], pattern) for pattern in registry.DERIVED)


def test_real_calls_write_no_more_than_their_policy(tmp_path, monkeypatch):
    # The corpus chooses its own library folder: put the environment back afterwards.
    for name in ("XDG_DATA_HOME", "HOME"):
        monkeypatch.setenv(name, os.environ.get(name, str(tmp_path)))
    corpus = script("worker-contract-corpus")
    run, policies, called, excess = corpus.dispatch, registry.policies(), set(), []

    def watched(request):
        writes = policies.get(request["operation"])
        if writes is None:
            return run(request)
        called.add(request["operation"])
        if writes == registry.CHANGES:
            return run(request)
        before = files(tmp_path)
        response = run(request)
        after = files(tmp_path)
        changed = {path for path in before if after.get(path) != before[path]}
        changed |= after.keys() - before.keys()
        if writes == registry.EXPORTS:
            changed = {path for path in changed if path in before or not at(request["destination"], path)}
        elif writes == registry.DERIVES:
            changed = {path for path in changed if not derived(request["path"], path)}
        elif writes == registry.KEEPS:
            # A new entry of the library: neither a project nor the entries already kept.
            library = str(composition_library.library_root(request.get("library_dir")))
            changed = {path for path in changed if path in before or not at(library, path)}
        elif writes in (registry.CREATES, registry.COPIES):
            # The projects already there, and the files beside them, stay as they were.
            projects = [path.removesuffix("project.json") for path in before if path.endswith("/project.json")]
            changed = {path for path in changed if path in before or path.startswith(tuple(projects))}
        elif writes == registry.RECOVERS:
            # Only the project to put back in order, or the preparation of the one being created.
            projects = {path.removesuffix("/project.json") for path in before if path.endswith("/project.json")}
            others = {path for path in projects if path != request["path"] and "/.project-creations/" not in path}
            changed = {path for path in changed if any(at(project, path) for project in others)}
        excess.extend((request["operation"], path) for path in changed)
        return response

    monkeypatch.setattr(corpus, "dispatch", watched)
    corpus.capture_corpus(tmp_path.resolve())
    assert excess == []
    assert called == set(policies), "every declared operation needs a real call in worker-contract-corpus.py"


def test_an_operation_without_a_known_policy_or_declared_twice_is_refused():
    def supplier_questions(request):
        return {}

    with pytest.raises(ValueError, match="write policy"):
        registry.operation(writes="sometimes")
    with pytest.raises(TypeError):
        registry.operation()
    registry.policies()
    with pytest.raises(ValueError, match="twice"):
        registry.operation(writes=registry.READS)(supplier_questions)


@pytest.mark.parametrize(
    "source",
    [
        "@operation()\ndef a(request): ...",
        "@operation(writes='reads')\ndef a(request): ...",
        "@operation(writes=SOMETIMES)\ndef a(request): ...",
        "@operation(READS)\ndef a(request): ...",
        "@operation(writes=READS, announced=QUIET)\ndef a(request): ...",
        "@operation(writes=READS)\ndef a(request): ...\noperation(writes=READS)(print)",
        "def a(request): ...",
    ],
)
def test_the_inventory_refuses_a_declaration_it_cannot_read(source):
    with pytest.raises(ValueError):
        inventory.declared(source)
