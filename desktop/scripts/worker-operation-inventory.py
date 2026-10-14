"""Read dispatch literals without importing or executing the worker."""
import ast
import json
from pathlib import Path
import sys


def operations(source):
    tree = ast.parse(source)
    dispatch = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "dispatch")
    result = set()
    for node in ast.walk(dispatch):
        if isinstance(node, ast.Call):
            direct_argument = any(isinstance(arg, ast.Name) and arg.id == "operation" for arg in node.args)
            safe = isinstance(node.func, ast.Name) and node.func.id in ("str", "isinstance")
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
    if not result:
        raise ValueError("No worker operations found")
    return sorted(result)


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "src/oxypanel/desktop_worker.py"
    try:
        print(json.dumps({"source": str(path), "operations": operations(path.read_text()), "execution": False}))
    except (ValueError, SyntaxError, StopIteration) as error:
        print(f"Inventaire worker incompatible : {error}", file=sys.stderr)
        raise SystemExit(1) from None
