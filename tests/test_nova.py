"""
tests/test_nova.py — Unit tests covering the lexer, parser, semantic analyzer,
interpreter, optimizer, and bytecode VM.

Run with:  pytest tests/ -v
"""

import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from lexer import tokenize
from parser import parse
from semantic import analyze
from interpreter import Interpreter
from optimizer import optimize
from bytecode import compile_to_bytecode
from vm import VM
from errors import NovaError, LexerError, ParserError, SemanticError, RuntimeErrorNova
from tokens import TT


def run_source(source, use_bytecode=False, do_optimize=False):
    tokens = tokenize(source)
    program = parse(tokens, source.splitlines())
    analyze(program)
    if do_optimize:
        program, _ = optimize(program)
    out = io.StringIO()
    if use_bytecode:
        main_code, functions = compile_to_bytecode(program)
        VM(functions, output_stream=out).run(main_code)
    else:
        Interpreter(output_stream=out).run(program)
    return out.getvalue()


# ---------------- Lexer ----------------

def test_lexer_basic_tokens():
    toks = tokenize('let x = 5')
    types = [t.type for t in toks]
    assert types == [TT.LET, TT.IDENTIFIER, TT.EQ, TT.NUMBER, TT.EOF]


def test_lexer_skips_comments():
    toks = tokenize('# comment\nlet x = 1 /* block\ncomment */\n')
    types = [t.type for t in toks]
    assert types == [TT.LET, TT.IDENTIFIER, TT.EQ, TT.NUMBER, TT.EOF]


def test_lexer_float_vs_int():
    toks = tokenize('let a = 5\nlet b = 5.5')
    values = [t.value for t in toks if t.type in (TT.NUMBER, TT.FLOAT)]
    assert values == [5, 5.5]


def test_lexer_unterminated_string_raises():
    with pytest.raises(LexerError):
        tokenize('let x = "unterminated')


# ---------------- Parser / semantic ----------------

def test_parser_missing_brace_gives_friendly_error():
    with pytest.raises(ParserError):
        parse(tokenize('if true { print(1)'))


def test_semantic_undeclared_variable():
    with pytest.raises(SemanticError):
        program = parse(tokenize('print(y)'))
        analyze(program)


def test_semantic_wrong_arity():
    src = 'func add(a,b){ return a+b }\nadd(1)'
    with pytest.raises(SemanticError):
        analyze(parse(tokenize(src)))


# ---------------- Interpreter: language features ----------------

def test_variables_and_print():
    assert run_source('let x = 10\nprint(x)') == "10\n"


def test_arithmetic():
    assert run_source('print(2 + 3 * 4)') == "14\n"


def test_string_interpolation():
    assert run_source('let name = "World"\nprint("Hello ${name}")') == "Hello World\n"


def test_if_else():
    src = 'let age = 16\nif age >= 18 { print("Adult") } else { print("Minor") }'
    assert run_source(src) == "Minor\n"


def test_repeat_loop():
    assert run_source('repeat 3 { print("hi") }') == "hi\nhi\nhi\n"


def test_while_loop():
    src = 'let i = 0\nwhile i < 3 { print(i) i = i + 1 }'
    assert run_source(src) == "0\n1\n2\n"


def test_for_in_loop():
    src = 'let nums = [1,2,3]\nfor n in nums { print(n) }'
    assert run_source(src) == "1\n2\n3\n"


def test_functions_and_recursion():
    src = 'func fib(n){ if n <= 1 { return n } return fib(n-1) + fib(n-2) }\nprint(fib(10))'
    assert run_source(src) == "55\n"


def test_arrays_and_indexing():
    assert run_source('let a = [10,20,30]\nprint(a[1])') == "20\n"


def test_dictionaries():
    src = 'let p = {"name": "Alex", "age": 20}\nprint(p.name)\nprint(p["age"])'
    assert run_source(src) == "Alex\n20\n"


def test_switch_statement():
    src = 'let day = 2\nswitch day { case 1: print("Mon") case 2: print("Tue") default: print("?") }'
    assert run_source(src) == "Tue\n"


def test_switch_default():
    src = 'let day = 9\nswitch day { case 1: print("Mon") default: print("Unknown") }'
    assert run_source(src) == "Unknown\n"


def test_break_and_continue():
    src = 'let i = 0\nwhile true { i = i + 1\n if i == 3 { break }\n print(i) }'
    assert run_source(src) == "1\n2\n"


def test_stdlib_functions():
    assert run_source('print(length([1,2,3]))') == "3\n"
    assert run_source('print(sqrt(9))') == "3.0\n"


def test_division_by_zero_raises_runtime_error():
    with pytest.raises(RuntimeErrorNova):
        run_source('let x = 5 / 0')


# ---------------- Optimizer ----------------

def test_constant_folding():
    program = parse(tokenize('let x = 2 + 3 * 4'))
    analyze(program)
    optimized, opt = optimize(program)
    assert opt.folds_applied >= 1
    out = io.StringIO()
    Interpreter(output_stream=out).run(optimized)


def test_dead_code_elimination():
    program = parse(tokenize('if false { print("never") }\nprint("after")'))
    analyze(program)
    optimized, opt = optimize(program)
    assert opt.dead_branches_removed == 1
    out = io.StringIO()
    Interpreter(output_stream=out).run(optimized)
    assert out.getvalue() == "after\n"


# ---------------- Bytecode VM ----------------

def test_bytecode_arithmetic():
    assert run_source('print(2 + 3 * 4)', use_bytecode=True) == "14\n"


def test_bytecode_functions():
    src = 'func fib(n){ if n <= 1 { return n } return fib(n-1) + fib(n-2) }\nprint(fib(10))'
    assert run_source(src, use_bytecode=True) == "55\n"


def test_bytecode_while_and_break():
    src = 'let i = 0\nwhile true { i = i + 1\n if i == 3 { break }\n print(i) }'
    assert run_source(src, use_bytecode=True) == "1\n2\n"


def test_bytecode_repeat():
    assert run_source('repeat 3 { print("hi") }', use_bytecode=True) == "hi\nhi\nhi\n"


def test_bytecode_arrays():
    assert run_source('let a = [10,20,30]\nprint(a[1])', use_bytecode=True) == "20\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
