"""Repair operators — the agent's action space.

Each operator takes a source string and yields a list of *candidate* source
strings, each differing from the original by one small, targeted edit. The
agent applies these under the guidance of the retrieved knowledge-base
pattern and lets the test oracle decide which candidate is correct. This is
mutation-based automated program repair: propose minimal edits, keep the one
the tests accept.

All transforms go through Python's ``ast`` module, so a candidate is only
ever emitted if it is syntactically valid.
"""
from __future__ import annotations

import ast
import copy
from dataclasses import dataclass

# Comparison-operator involutions used by the swap/flip operators.
_INVERT_DIR = {ast.Lt: ast.Gt, ast.Gt: ast.Lt, ast.LtE: ast.GtE,
               ast.GtE: ast.LtE}
_FLIP_STRICT = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE,
                ast.GtE: ast.Gt}


@dataclass
class Candidate:
    source: str
    operator: str
    description: str


def _unparse(tree: ast.AST) -> str:
    return ast.unparse(tree)


def _comparison_variants(source: str, mapping: dict, operator: str,
                         label: str) -> list[Candidate]:
    """Generate one candidate per Compare node whose op is remapped, plus a
    single 'flip them all' candidate."""
    base = ast.parse(source)
    compares = [n for n in ast.walk(base) if isinstance(n, ast.Compare)]
    out: list[Candidate] = []

    for idx in range(len(compares)):
        tree = ast.parse(source)
        node = [n for n in ast.walk(tree)
                if isinstance(n, ast.Compare)][idx]
        changed = False
        for i, op in enumerate(node.ops):
            if type(op) in mapping:
                node.ops[i] = mapping[type(op)]()
                changed = True
        if changed:
            ast.fix_missing_locations(tree)
            out.append(Candidate(_unparse(tree), operator,
                                  f"{label} at comparison #{idx + 1}"))

    # "All at once" — useful when several comparisons are uniformly wrong.
    tree = ast.parse(source)
    changed_any = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for i, op in enumerate(node.ops):
                if type(op) in mapping:
                    node.ops[i] = mapping[type(op)]()
                    changed_any = True
    if changed_any:
        ast.fix_missing_locations(tree)
        cand = Candidate(_unparse(tree), operator, f"{label} (all comparisons)")
        if cand.source not in {c.source for c in out}:
            out.append(cand)
    return out


def swap_comparisons(source: str) -> list[Candidate]:
    """Flip comparison *direction* (< <-> >, <= <-> >=)."""
    return _comparison_variants(source, _INVERT_DIR, "swap_comparisons",
                                "flip comparison direction")


def flip_boundaries(source: str) -> list[Candidate]:
    """Flip strict vs. non-strict boundaries (< <-> <=, > <-> >=)."""
    return _comparison_variants(source, _FLIP_STRICT, "flip_boundaries",
                                "flip boundary strictness")


def swap_string_literals(source: str) -> list[Candidate]:
    """Swap pairs of string constants (fixes swapped hint labels)."""
    base = ast.parse(source)
    str_nodes = [n for n in ast.walk(base)
                 if isinstance(n, ast.Constant) and isinstance(n.value, str)
                 and n.value.strip()]
    values = [n.value for n in str_nodes]
    out: list[Candidate] = []
    # Cap the search: only consider the first handful of distinct strings.
    limit = min(len(values), 6)
    for i in range(limit):
        for j in range(i + 1, limit):
            if values[i] == values[j]:
                continue
            tree = ast.parse(source)
            nodes = [n for n in ast.walk(tree)
                     if isinstance(n, ast.Constant)
                     and isinstance(n.value, str) and n.value.strip()]
            nodes[i].value, nodes[j].value = values[j], values[i]
            ast.fix_missing_locations(tree)
            out.append(Candidate(
                _unparse(tree), "swap_string_literals",
                f"swap '{values[i]}' <-> '{values[j]}'"))
    return out


def off_by_one(source: str) -> list[Candidate]:
    """Adjust each integer literal by +/- 1 (one literal at a time)."""
    base = ast.parse(source)
    count = sum(
        1 for n in ast.walk(base)
        if isinstance(n, ast.Constant) and isinstance(n.value, bool) is False
        and isinstance(n.value, int))
    out: list[Candidate] = []
    for idx in range(count):
        for delta in (1, -1):
            tree = ast.parse(source)
            ints = [n for n in ast.walk(tree)
                    if isinstance(n, ast.Constant)
                    and isinstance(n.value, bool) is False
                    and isinstance(n.value, int)]
            node = ints[idx]
            original = node.value
            node.value = original + delta
            ast.fix_missing_locations(tree)
            out.append(Candidate(
                _unparse(tree), "off_by_one",
                f"change literal {original} -> {original + delta}"))
    return out


class _AugmentAssign(ast.NodeTransformer):
    def __init__(self, target_index: int):
        self.target_index = target_index
        self.seen = -1

    def visit_Assign(self, node: ast.Assign):
        if (len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)):
            self.seen += 1
            if self.seen == self.target_index:
                return ast.AugAssign(
                    target=ast.Name(id=node.targets[0].id, ctx=ast.Store()),
                    op=ast.Add(), value=node.value)
        return node


def augment_assignment(source: str) -> list[Candidate]:
    """Turn ``x = expr`` into ``x += expr`` (fixes overwritten accumulators)."""
    base = ast.parse(source)
    eligible = [n for n in ast.walk(base)
                if isinstance(n, ast.Assign) and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Name)]
    out: list[Candidate] = []
    for idx in range(len(eligible)):
        tree = _AugmentAssign(idx).visit(copy.deepcopy(base))
        ast.fix_missing_locations(tree)
        out.append(Candidate(
            _unparse(tree), "augment_assignment",
            f"convert assignment #{idx + 1} to '+='"))
    return out


def guard_int_cast(source: str) -> list[Candidate]:
    """Wrap a function body that performs an int() cast in try/except.

    Produces a variant that returns ``-1`` on ValueError/TypeError — the
    standard 'validate the input' fix.
    """
    base = ast.parse(source)
    funcs = [n for n in ast.walk(base) if isinstance(n, ast.FunctionDef)]

    def contains_int_call(fn: ast.FunctionDef) -> bool:
        for n in ast.walk(fn):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                    and n.func.id == "int"):
                return True
        return False

    def already_guarded(fn: ast.FunctionDef) -> bool:
        return any(isinstance(n, ast.Try) for n in ast.walk(fn))

    out: list[Candidate] = []
    for target in funcs:
        if not contains_int_call(target) or already_guarded(target):
            continue
        tree = ast.parse(source)
        fn = [n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == target.name][0]
        handler = ast.ExceptHandler(
            type=ast.Tuple(
                elts=[ast.Name(id="ValueError", ctx=ast.Load()),
                      ast.Name(id="TypeError", ctx=ast.Load())],
                ctx=ast.Load()),
            name=None,
            body=[ast.Return(value=ast.Constant(value=-1))])
        try_node = ast.Try(body=fn.body, handlers=[handler],
                           orelse=[], finalbody=[])
        fn.body = [try_node]
        ast.fix_missing_locations(tree)
        out.append(Candidate(
            _unparse(tree), "guard_int_cast",
            f"guard int() cast in {target.name}() with try/except -> -1"))
    return out


# Registry consumed by the agent; order is the default fallback priority.
OPERATORS = {
    "swap_comparisons": swap_comparisons,
    "swap_string_literals": swap_string_literals,
    "off_by_one": off_by_one,
    "flip_boundaries": flip_boundaries,
    "augment_assignment": augment_assignment,
    "guard_int_cast": guard_int_cast,
}


def generate_candidates(source: str, operator: str) -> list[Candidate]:
    fn = OPERATORS.get(operator)
    if fn is None:
        return []
    return fn(source)
