"""Read the operations of the worker without importing or executing it.

Two sources: the functions declared with `@operation(writes=...)` in the domain modules that
operation_registry.py names, and any branch written by hand in desktop_worker.dispatch.
"""
import ast
import json
from pathlib import Path
import sys


POLICIES = ("READS", "DERIVES", "EXPORTS", "KEEPS", "CREATES", "COPIES", "CHANGES", "RECOVERS")


def domains(source):
    """The literal names of the domain modules."""
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and [getattr(target, "id", None) for target in node.targets] == ["DOMAINS"]:
            names = ast.literal_eval(node.value)
            if not names or not all(isinstance(name, str) and name.isidentifier() for name in names):
                break
            return names
    raise ValueError("operation_registry.DOMAINS must be a literal tuple of module names")


def declared(source):
    """Operation name to write policy, for one domain module."""
    result = {}
    tree = ast.parse(source)
    marks = [node for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == "operation"]
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        for mark in node.decorator_list:
            if not isinstance(mark, ast.Call) or not isinstance(mark.func, ast.Name) or mark.func.id != "operation":
                continue
            marks.remove(mark.func)
            given = {keyword.arg: keyword.value for keyword in mark.keywords}
            policy = given.get("writes")
            silent = given.pop("announced", None)
            if silent is not None and not (isinstance(silent, ast.Constant) and silent.value is False):
                raise ValueError(f"{node.name}: announced can only be the literal False")
            if mark.args or set(given) != {"writes"} or not isinstance(policy, ast.Name) or policy.id not in POLICIES:
                raise ValueError(f"{node.name}: declare a literal write policy")
            if node.name in result:
                raise ValueError(f"{node.name}: declared twice")
            result[node.name] = policy.id.lower()
    if marks:
        raise ValueError("Operations are declared only by @operation(...) on a function of the module")
    if not result:
        raise ValueError("A domain module declares no operation")
    return result


def routes_to_registry(source):
    """dispatch hands an operation to its declaration through this single call."""
    return any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "registered_handler"
               for node in ast.walk(ast.parse(source)))


def inventory(path):
    """Branches of dispatch, and declared operations with their write policy."""
    source = path.read_text()
    branches, policies = operations(source), {}
    if routes_to_registry(source):
        for name in domains((path.parent / "operation_registry.py").read_text()):
            for operation_name, policy in declared((path.parent / f"{name}.py").read_text()).items():
                if operation_name in policies or operation_name in branches:
                    raise ValueError(f"{operation_name}: declared twice")
                policies[operation_name] = policy
    return branches, dict(sorted(policies.items()))


def operations(source):
    tree = ast.parse(source)
    dispatch = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "dispatch")
    result = set()
    for node in ast.walk(dispatch):
        if isinstance(node, ast.Call):
            direct_argument = any(isinstance(arg, ast.Name) and arg.id == "operation" for arg in node.args)
            safe = isinstance(node.func, ast.Name) and node.func.id in ("str", "isinstance", "is_announced", "registered_handler")
            member = isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "operation"
            if member or (direct_argument and not safe):
                raise ValueError("Dynamic operation routing must extend the inventory reader explicitly")
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Name) and node.slice.id == "operation":
            raise ValueError("Dynamic operation table is not covered by literal dispatch")
        if isinstance(node, ast.Match) and isinstance(node.subject, ast.Name) and node.subject.id == "operation":
            raise ValueError("Match dispatch must extend the inventory reader explicitly")
        if not isinstance(node, ast.Compare) or not isinstance(node.left, ast.Name) or node.left.id != "operation":
            continue
        if len(node.ops) != 1 or len(node.comparators) != 1:
            raise ValueError("Operation dispatch must use a single explicit comparison")
        value = node.comparators[0]
        if isinstance(node.ops[0], (ast.Eq, ast.NotEq)) and isinstance(value, ast.Constant) and isinstance(value.value, str):
            result.add(value.value)
        elif isinstance(node.ops[0], (ast.In, ast.NotIn)) and isinstance(value, (ast.Tuple, ast.List, ast.Set)):
            for item in value.elts:
                if not isinstance(item, ast.Constant) or not isinstance(item.value, str):
                    raise ValueError("Operation dispatch must use literal names")
                result.add(item.value)
        else:
            raise ValueError("Unrecognized operation dispatch: extend the inventory reader explicitly")
    if not result and not routes_to_registry(source):
        raise ValueError("No worker operations found")
    return sorted(result)


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "src/oxypanel/desktop_worker.py"
    try:
        branches, policies = inventory(path)
        print(json.dumps({"source": str(path), "operations": sorted([*branches, *policies]), "branches": branches,
                          "declared": policies, "execution": False}))
    except (ValueError, SyntaxError, StopIteration, OSError) as error:
        print(f"Inventaire worker incompatible : {error}", file=sys.stderr)
        raise SystemExit(1) from None
