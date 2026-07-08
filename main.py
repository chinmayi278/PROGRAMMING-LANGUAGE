#!/usr/bin/env python3
"""
main.py — NovaScript CLI.

Usage:
    python main.py run file.nova                 Execute a program (tree-walking interpreter)
    python main.py run file.nova --debug          Show tokens, AST, execution trace, memory, stats
    python main.py run file.nova --optimize       Run constant folding / dead-code elimination first
    python main.py run file.nova --bytecode       Compile to bytecode and execute on the NovaScript VM
    python main.py run file.nova --ast            Print a readable AST tree and exit
    python main.py run file.nova --ast-json       Print the AST as JSON and exit
    python main.py run file.nova --tokens         Print the token stream and exit
    python main.py repl                           Start the interactive REPL
"""

import argparse
import json
import sys

from lexer import tokenize
from parser import parse
from semantic import analyze
from interpreter import Interpreter
from optimizer import optimize
from errors import NovaError
import ast_view


def read_source(path):
    with open(path, "r") as f:
        return f.read()


def print_tokens(tokens):
    print("TOKENS")
    print("-" * 40)
    for t in tokens:
        if t.value is None:
            print(f"{t.type.name}")
        else:
            print(f"{t.type.name}({t.value})")
    print()


def run_file(path, debug=False, use_bytecode=False, do_optimize=False,
             show_ast=False, show_ast_json=False, show_tokens=False):
    source = read_source(path)
    source_lines = source.splitlines()

    try:
        tokens = tokenize(source)

        if show_tokens or debug:
            print_tokens(tokens)

        program = parse(tokens, source_lines)

        if show_ast_json:
            print(json.dumps(program.to_dict(), indent=2))
            return

        if show_ast or debug:
            if debug:
                print("AST")
                print("-" * 40)
            print(ast_view.render_tree(program))
            print()

        analyze(program)

        fold_count = dead_count = 0
        if do_optimize:
            program, opt = optimize(program)
            fold_count = opt.folds_applied
            dead_count = opt.dead_branches_removed
            if debug:
                print(f"OPTIMIZER  (folded {fold_count} expression(s), "
                      f"removed {dead_count} dead branch(es))")
                print("-" * 40)
                print(ast_view.render_tree(program))
                print()

        if debug:
            print("OUTPUT")
            print("-" * 40)

        if use_bytecode:
            from bytecode import compile_to_bytecode, format_bytecode
            from vm import VM
            main_code, functions = compile_to_bytecode(program)
            if debug:
                print("(bytecode mode)")
                print(format_bytecode(main_code))
                print()
            vm = VM(functions, output_stream=sys.stdout)
            vm.run(main_code)
        else:
            trace = [] if debug else None
            interp = Interpreter(output_stream=sys.stdout, trace=trace)
            interp.run(program)
            if debug:
                print()
                print("EXECUTION TRACE")
                print("-" * 40)
                print("\n".join(trace))
                print()
                print("MEMORY")
                print("-" * 40)
                flat = interp.globals.all_flat()
                if flat:
                    for k, v in flat.items():
                        print(f"{k} = {v!r}")
                else:
                    print("(no global variables)")
                print()
                print("RUNTIME STATISTICS")
                print("-" * 40)
                print(interp.stats.report(interp.globals))

    except NovaError as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(prog="nova", description="NovaScript compiler & interpreter")
    sub = parser.add_subparsers(dest="command")

    run_p = sub.add_parser("run", help="Run a .nova file")
    run_p.add_argument("file")
    run_p.add_argument("--debug", action="store_true", help="Show tokens, AST, trace, memory, stats")
    run_p.add_argument("--bytecode", action="store_true", help="Execute via the bytecode VM")
    run_p.add_argument("--optimize", action="store_true", help="Run optimizer passes first")
    run_p.add_argument("--ast", action="store_true", help="Print AST tree and exit")
    run_p.add_argument("--ast-json", action="store_true", help="Print AST as JSON and exit")
    run_p.add_argument("--tokens", action="store_true", help="Print token stream and exit")

    sub.add_parser("repl", help="Start the interactive REPL")

    args = parser.parse_args()

    if args.command == "repl" or args.command is None:
        from repl import start_repl
        start_repl()
        return

    if args.command == "run":
        run_file(args.file, debug=args.debug, use_bytecode=args.bytecode,
                  do_optimize=args.optimize, show_ast=args.ast,
                  show_ast_json=args.ast_json, show_tokens=args.tokens)


if __name__ == "__main__":
    main()
