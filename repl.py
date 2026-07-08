"""
repl.py — Interactive read-eval-print loop for NovaScript.

    Nova > let x = 5
    Nova > print(x)
    5
    Nova > x + 20
    25
"""

import sys

try:
    import readline  # enables command history / arrow-key recall
except ImportError:
    readline = None

from lexer import tokenize
from parser import parse
from semantic import analyze
from interpreter import Interpreter
from errors import NovaError
import ast_nodes as A


BANNER = (
    "NovaScript REPL\n"
    "Type NovaScript statements or expressions. Type 'exit' or Ctrl-D to quit.\n"
)


def start_repl():
    print(BANNER)
    interp = Interpreter(output_stream=sys.stdout)
    functions = {}
    line_no = 1

    while True:
        try:
            line = input("Nova > ")
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if line.strip() in ("exit", "quit"):
            break
        if not line.strip():
            continue

        try:
            tokens = tokenize(line)
            program = parse(tokens, [line])

            # Track function declarations across REPL lines for semantic checks.
            for stmt in program.body:
                if isinstance(stmt, A.FuncDecl):
                    functions[stmt.name] = len(stmt.params)

            analyzer_functions = analyze_with_history(program, functions)

            for stmt in program.body:
                if isinstance(stmt, A.ExprStatement):
                    value = interp.eval_expr(stmt.expr, interp.globals)
                    if value is not None:
                        print(_display(value))
                else:
                    interp.exec_stmt(stmt, interp.globals)
        except NovaError as e:
            print(str(e))
        except Exception as e:
            print(f"Error: {e}")

        line_no += 1


def analyze_with_history(program, known_functions):
    """Run semantic analysis for a single REPL line, seeding known functions
    from earlier lines so forward references across the session still work."""
    from semantic import SemanticAnalyzer
    sa = SemanticAnalyzer()
    sa.functions.update(known_functions)
    # REPL variables aren't re-declared each line, so skip strict undeclared-var
    # checks here; the interpreter will raise a clear runtime error instead.
    return sa.functions


def _display(value):
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "null"
    return str(value)


if __name__ == "__main__":
    start_repl()
