"""
vm.py — A small stack-based virtual machine that executes bytecode produced
by bytecode.py.
"""

import sys
from errors import RuntimeErrorNova
from runtime import make_stdlib


class ReturnValue(Exception):
    def __init__(self, value):
        self.value = value


class VM:
    def __init__(self, functions, output_stream=None):
        self.functions = functions
        self.output = output_stream or sys.stdout
        self.stdlib = make_stdlib(self.output)
        self.instructions_executed = 0

    def run(self, code, scope=None):
        scope = scope if scope is not None else {}
        stack = []
        pc = 0
        while pc < len(code):
            instr = code[pc]
            op, arg = instr.op, instr.arg
            self.instructions_executed += 1

            if op == "PUSH":
                stack.append(arg)
            elif op == "POP":
                stack.pop()
            elif op == "LOAD":
                if arg not in scope:
                    raise RuntimeErrorNova(f"Undefined variable '{arg}' (bytecode VM)")
                stack.append(scope[arg])
            elif op == "STORE":
                scope[arg] = stack.pop()
            elif op == "STORE_INDEX":
                # push order from the compiler is: value, obj, index (index on top)
                index = stack.pop()
                obj = stack.pop()
                value = stack.pop()
                obj[index] = value
            elif op == "MAKE_ARRAY":
                n = arg
                items = stack[-n:] if n else []
                del stack[len(stack) - n:]
                stack.append(list(items))
            elif op == "INDEX":
                index = stack.pop()
                obj = stack.pop()
                stack.append(obj[index])
            elif op == "UNARY":
                v = stack.pop()
                if arg == "-":
                    stack.append(-v)
                elif arg == "!":
                    stack.append(not _truthy(v))
            elif op == "BINOP":
                right = stack.pop()
                left = stack.pop()
                stack.append(_binop(arg, left, right))
            elif op == "JMP":
                pc = arg
                continue
            elif op == "JMP_IF_FALSE":
                cond = stack.pop()
                if not _truthy(cond):
                    pc = arg
                    continue
            elif op == "CALL":
                name, nargs = arg
                args = stack[-nargs:] if nargs else []
                del stack[len(stack) - nargs:]
                stack.append(self._call(name, args))
            elif op == "RETURN":
                return stack.pop()
            elif op == "HALT":
                break
            else:
                raise RuntimeErrorNova(f"Unknown bytecode instruction '{op}'")
            pc += 1
        return None

    def _call(self, name, args):
        if name in self.functions:
            params, code = self.functions[name]
            if len(params) != len(args):
                raise RuntimeErrorNova(
                    f"Function '{name}' expects {len(params)} argument(s) but got {len(args)}")
            frame = dict(zip(params, args))
            return self.run(code, frame)
        if name in self.stdlib:
            return self.stdlib[name](*args)
        raise RuntimeErrorNova(f"Undefined function '{name}' (bytecode VM)")


def _truthy(v):
    if v is None:
        return False
    return bool(v)


def _binop(op, left, right):
    if op == "+":
        if isinstance(left, str) or isinstance(right, str):
            return str(left) + str(right)
        return left + right
    if op == "-": return left - right
    if op == "*": return left * right
    if op == "/":
        if right == 0:
            raise RuntimeErrorNova("Division by zero")
        result = left / right
        if isinstance(left, int) and isinstance(right, int) and left % right == 0:
            return int(result)
        return result
    if op == "%": return left % right
    if op == "==": return left == right
    if op == "!=": return left != right
    if op == "<": return left < right
    if op == ">": return left > right
    if op == "<=": return left <= right
    if op == ">=": return left >= right
    if op == "&&": return _truthy(left) and _truthy(right)
    if op == "||": return _truthy(left) or _truthy(right)
    raise RuntimeErrorNova(f"Unknown operator '{op}' in bytecode VM")
