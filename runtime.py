"""
runtime.py — Execution environment, standard library, and runtime statistics.
"""

import math
import random as _random
import sys
import time as _time


class Environment:
    """A chain of variable scopes (like a call stack frame)."""

    def __init__(self, parent=None):
        self.vars = {}
        self.parent = parent

    def declare(self, name, value):
        self.vars[name] = value

    def get(self, name):
        env = self
        while env:
            if name in env.vars:
                return env.vars[name]
            env = env.parent
        raise NameError(name)

    def set(self, name, value):
        env = self
        while env:
            if name in env.vars:
                env.vars[name] = value
                return
            env = env.parent
        # implicit global declare (shouldn't normally happen; semantic pass catches it)
        self.vars[name] = value

    def all_flat(self):
        """Flatten the whole chain into one dict, innermost scope wins (for memory table)."""
        flat = {}
        chain = []
        env = self
        while env:
            chain.append(env)
            env = env.parent
        for env in reversed(chain):
            flat.update(env.vars)
        return flat


class NovaFunction:
    """A user-defined NovaScript function (closure)."""

    def __init__(self, decl, closure_env):
        self.decl = decl
        self.closure_env = closure_env

    def __repr__(self):
        return f"<func {self.decl.name}>"


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


class ReturnSignal(Exception):
    def __init__(self, value):
        self.value = value


class Stats:
    """Tracks runtime statistics for the --debug / stats report."""

    def __init__(self):
        self.start_time = None
        self.end_time = None
        self.variables_created = 0
        self.functions_defined = 0
        self.loop_iterations = 0
        self.instructions_executed = 0

    def start(self):
        self.start_time = _time.perf_counter()

    def stop(self):
        self.end_time = _time.perf_counter()

    @property
    def elapsed_ms(self):
        if self.start_time is None or self.end_time is None:
            return 0.0
        return (self.end_time - self.start_time) * 1000

    def report(self, env):
        mem = _estimate_memory(env)
        lines = [
            "Execution Time     : {:.3f} ms".format(self.elapsed_ms),
            "Variables Declared : {}".format(self.variables_created),
            "Functions Defined  : {}".format(self.functions_defined),
            "Loop Iterations    : {}".format(self.loop_iterations),
            "Memory Used (est.) : {:.2f} KB".format(mem / 1024),
        ]
        return "\n".join(lines)


def _estimate_memory(env):
    total = 0
    for v in env.all_flat().values():
        total += sys.getsizeof(v)
    return total


# ---------------- Standard library ----------------

def _to_display(value):
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "null"
    if isinstance(value, dict):
        return "{" + ", ".join(f'"{k}": {_to_display(v)}' for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_to_display(v) for v in value) + "]"
    return str(value)


def make_stdlib(output_stream):
    def sqrt(x):
        return math.sqrt(x)

    def length(x):
        return len(x)

    def sort(arr):
        return sorted(arr)

    def random_fn(*args):
        if len(args) == 2:
            return _random.randint(args[0], args[1])
        return _random.random()

    def time_fn():
        return _time.time()

    def read_fn(path):
        with open(path, "r") as f:
            return f.read()

    def range_fn(*args):
        return list(range(*args))

    def type_fn(x):
        if isinstance(x, bool):
            return "Boolean"
        if isinstance(x, int):
            return "Integer"
        if isinstance(x, float):
            return "Float"
        if isinstance(x, str):
            return "String"
        if isinstance(x, list):
            return "Array"
        if isinstance(x, dict):
            return "Dictionary"
        if x is None:
            return "Null"
        return "Unknown"

    def append_fn(arr, item):
        arr.append(item)
        return arr

    def keys_fn(d):
        return list(d.keys())

    def values_fn(d):
        return list(d.values())

    def print_fn(*args):
        output_stream.write(" ".join(_to_display(a) for a in args) + "\n")
        return None

    def input_fn(prompt=""):
        if prompt:
            output_stream.write(str(prompt))
        return input()

    return {
        "print": print_fn,
        "input": input_fn,
        "length": length,
        "sort": sort,
        "random": random_fn,
        "time": time_fn,
        "sqrt": sqrt,
        "read": read_fn,
        "range": range_fn,
        "type": type_fn,
        "append": append_fn,
        "keys": keys_fn,
        "values": values_fn,
        "str": lambda x: _to_display(x),
        "int": lambda x: int(x),
        "float": lambda x: float(x),
        "upper": lambda x: x.upper(),
        "lower": lambda x: x.lower(),
    }


# A tiny set of "modules" importable via `import math` / `import utils`
MODULES = {
    "math": {"PI": math.pi, "E": math.e, "sqrt": math.sqrt, "pow": pow, "abs": abs},
    "utils": {"double": lambda x: x * 2, "square": lambda x: x * x},
}
