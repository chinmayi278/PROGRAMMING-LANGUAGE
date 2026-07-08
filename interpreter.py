"""
interpreter.py — Tree-walking interpreter that executes a NovaScript AST.
"""

import re
import sys

import ast_nodes as A
from errors import RuntimeErrorNova
from runtime import (Environment, NovaFunction, BreakSignal, ContinueSignal,
                      ReturnSignal, Stats, make_stdlib, MODULES)

INTERP_RE = re.compile(r"\$\{([^}]*)\}")


class Interpreter:
    def __init__(self, output_stream=None, trace=None):
        self.output = output_stream or sys.stdout
        self.globals = Environment()
        self.stdlib = make_stdlib(self.output)
        self.stats = Stats()
        self.trace = trace  # optional list to append execution-trace strings to (debug mode)

    # ---------------- public API ----------------
    def run(self, program):
        self.stats.start()
        try:
            self.exec_block(program.body, self.globals)
        finally:
            self.stats.stop()

    # ---------------- statements ----------------
    def exec_block(self, statements, env):
        for stmt in statements:
            self.exec_stmt(stmt, env)

    def exec_stmt(self, node, env):
        method = getattr(self, f"exec_{type(node).__name__}", None)
        if method is None:
            raise RuntimeErrorNova(f"No executor for statement {type(node).__name__}", line=getattr(node, "line", None))
        self._log(f"EXEC {type(node).__name__}")
        method(node, env)

    def _log(self, msg):
        if self.trace is not None:
            self.trace.append(msg)

    def exec_Block(self, node, env):
        self.exec_block(node.body, Environment(parent=env))

    def exec_VarDecl(self, node, env):
        value = self.eval_expr(node.expr, env)
        env.declare(node.name, value)
        self.stats.variables_created += 1
        self._log(f"  {node.name} = {value!r}")

    def exec_Assign(self, node, env):
        value = self.eval_expr(node.expr, env)
        if node.op == "+=":
            value = self._binop("+", self._get_target(node.target, env), value, node.line)
        elif node.op == "-=":
            value = self._binop("-", self._get_target(node.target, env), value, node.line)
        self._assign_target(node.target, value, env)

    def _get_target(self, target, env):
        return self.eval_expr(target, env)

    def _assign_target(self, target, value, env):
        if isinstance(target, A.Identifier):
            env.set(target.name, value)
        elif isinstance(target, A.IndexExpr):
            obj = self.eval_expr(target.obj, env)
            idx = self.eval_expr(target.index, env)
            obj[idx] = value
        elif isinstance(target, A.MemberAccess):
            obj = self.eval_expr(target.obj, env)
            obj[target.prop] = value
        else:
            raise RuntimeErrorNova("Invalid assignment target", line=getattr(target, "line", None))

    def exec_FuncDecl(self, node, env):
        env.declare(node.name, NovaFunction(node, env))
        self.stats.functions_defined += 1

    def exec_If(self, node, env):
        if self._truthy(self.eval_expr(node.cond, env)):
            self.exec_block(node.then_branch.body, Environment(parent=env))
        elif node.else_branch is not None:
            if isinstance(node.else_branch, A.If):
                self.exec_stmt(node.else_branch, env)
            else:
                self.exec_block(node.else_branch.body, Environment(parent=env))

    def exec_Repeat(self, node, env):
        count = self.eval_expr(node.count_expr, env)
        for i in range(int(count)):
            loop_env = Environment(parent=env)
            if node.var_name:
                loop_env.declare(node.var_name, i)
            self.stats.loop_iterations += 1
            try:
                self.exec_block(node.body.body, loop_env)
            except BreakSignal:
                break
            except ContinueSignal:
                continue

    def exec_While(self, node, env):
        while self._truthy(self.eval_expr(node.cond, env)):
            self.stats.loop_iterations += 1
            try:
                self.exec_block(node.body.body, Environment(parent=env))
            except BreakSignal:
                break
            except ContinueSignal:
                continue

    def exec_ForIn(self, node, env):
        iterable = self.eval_expr(node.iterable, env)
        for item in iterable:
            loop_env = Environment(parent=env)
            loop_env.declare(node.var_name, item)
            self.stats.loop_iterations += 1
            try:
                self.exec_block(node.body.body, loop_env)
            except BreakSignal:
                break
            except ContinueSignal:
                continue

    def exec_Switch(self, node, env):
        value = self.eval_expr(node.expr, env)
        for case in node.cases:
            case_val = self.eval_expr(case.value, env)
            if value == case_val:
                self.exec_block(case.body, Environment(parent=env))
                return
        if node.default_body is not None:
            self.exec_block(node.default_body, Environment(parent=env))

    def exec_Return(self, node, env):
        value = self.eval_expr(node.expr, env) if node.expr is not None else None
        raise ReturnSignal(value)

    def exec_Break(self, node, env):
        raise BreakSignal()

    def exec_Continue(self, node, env):
        raise ContinueSignal()

    def exec_Import(self, node, env):
        mod = MODULES.get(node.name)
        if mod is None:
            raise RuntimeErrorNova(f"No such module '{node.name}'", line=node.line,
                                    hint="Available modules: " + ", ".join(MODULES))
        env.declare(node.name, dict(mod))

    def exec_ExprStatement(self, node, env):
        self.eval_expr(node.expr, env)

    # ---------------- expressions ----------------
    def eval_expr(self, node, env):
        method = getattr(self, f"eval_{type(node).__name__}", None)
        if method is None:
            raise RuntimeErrorNova(f"No evaluator for expression {type(node).__name__}", line=getattr(node, "line", None))
        return method(node, env)

    def eval_Literal(self, node, env):
        if isinstance(node.value, str):
            return self._interpolate(node.value, env)
        return node.value

    def _interpolate(self, text, env):
        if "${" not in text:
            return text

        def repl(m):
            expr_src = m.group(1)
            from lexer import tokenize
            from parser import parse
            toks = tokenize(expr_src)
            prog = parse(toks)
            if not prog.body:
                return ""
            value = self.eval_expr(prog.body[0].expr, env)
            from runtime import Environment as _E
            return _to_str(value)

        return INTERP_RE.sub(repl, text)

    def eval_Identifier(self, node, env):
        try:
            return env.get(node.name)
        except NameError:
            raise RuntimeErrorNova(f"Undefined variable '{node.name}'", line=node.line)

    def eval_ArrayLiteral(self, node, env):
        return [self.eval_expr(e, env) for e in node.elements]

    def eval_DictLiteral(self, node, env):
        return {self.eval_expr(k, env): self.eval_expr(v, env) for k, v in node.pairs}

    def eval_IndexExpr(self, node, env):
        obj = self.eval_expr(node.obj, env)
        idx = self.eval_expr(node.index, env)
        try:
            return obj[idx]
        except (IndexError, KeyError, TypeError) as e:
            raise RuntimeErrorNova(f"Invalid index access: {e}", line=node.line)

    def eval_MemberAccess(self, node, env):
        obj = self.eval_expr(node.obj, env)
        if isinstance(obj, dict):
            if node.prop not in obj:
                raise RuntimeErrorNova(f"Key '{node.prop}' not found", line=node.line)
            return obj[node.prop]
        raise RuntimeErrorNova(f"Cannot access property '.{node.prop}' on non-dictionary value", line=node.line)

    def eval_UnaryOp(self, node, env):
        val = self.eval_expr(node.expr, env)
        if node.op == "-":
            return -val
        if node.op == "!":
            return not self._truthy(val)
        raise RuntimeErrorNova(f"Unknown unary operator '{node.op}'", line=node.line)

    def eval_BinOp(self, node, env):
        if node.op == "&&":
            left = self.eval_expr(node.left, env)
            if not self._truthy(left):
                return False
            return self._truthy(self.eval_expr(node.right, env))
        if node.op == "||":
            left = self.eval_expr(node.left, env)
            if self._truthy(left):
                return True
            return self._truthy(self.eval_expr(node.right, env))
        left = self.eval_expr(node.left, env)
        right = self.eval_expr(node.right, env)
        return self._binop(node.op, left, right, node.line)

    def _binop(self, op, left, right, line):
        try:
            if op == "+":
                if isinstance(left, str) or isinstance(right, str):
                    return _to_str(left) + _to_str(right)
                if isinstance(left, list):
                    return left + right
                return left + right
            if op == "-":
                return left - right
            if op == "*":
                return left * right
            if op == "/":
                if right == 0:
                    raise RuntimeErrorNova("Division by zero", line=line)
                result = left / right
                if isinstance(left, int) and isinstance(right, int) and left % right == 0:
                    return int(result)
                return result
            if op == "%":
                return left % right
            if op == "==":
                return left == right
            if op == "!=":
                return left != right
            if op == "<":
                return left < right
            if op == ">":
                return left > right
            if op == "<=":
                return left <= right
            if op == ">=":
                return left >= right
        except TypeError as e:
            raise RuntimeErrorNova(f"Type error in '{op}' operation: {e}", line=line)
        raise RuntimeErrorNova(f"Unknown operator '{op}'", line=line)

    def eval_Call(self, node, env):
        args = [self.eval_expr(a, env) for a in node.args]

        # dotted call, e.g. math.sqrt(9)
        if isinstance(node.callee, A.MemberAccess):
            obj = self.eval_expr(node.callee.obj, env)
            fn = obj.get(node.callee.prop) if isinstance(obj, dict) else None
            if fn is None:
                raise RuntimeErrorNova(f"'{node.callee.prop}' is not callable", line=node.line)
            return fn(*args)

        if isinstance(node.callee, A.Identifier):
            name = node.callee.name
            if name in self.stdlib:
                try:
                    return self.stdlib[name](*args)
                except Exception as e:
                    raise RuntimeErrorNova(f"Error calling built-in '{name}': {e}", line=node.line)
            try:
                fn = env.get(name)
            except NameError:
                raise RuntimeErrorNova(f"Undefined function '{name}'", line=node.line)
            return self._call_function(fn, args, node.line)

        callee_val = self.eval_expr(node.callee, env)
        return self._call_function(callee_val, args, node.line)

    def _call_function(self, fn, args, line):
        if callable(fn) and not isinstance(fn, NovaFunction):
            return fn(*args)
        if not isinstance(fn, NovaFunction):
            raise RuntimeErrorNova("Attempted to call a non-function value", line=line)
        if len(args) != len(fn.decl.params):
            raise RuntimeErrorNova(
                f"Function '{fn.decl.name}' expects {len(fn.decl.params)} argument(s) but got {len(args)}",
                line=line)
        call_env = Environment(parent=fn.closure_env)
        for pname, aval in zip(fn.decl.params, args):
            call_env.declare(pname, aval)
        try:
            self.exec_block(fn.decl.body.body, call_env)
        except ReturnSignal as r:
            return r.value
        return None

    @staticmethod
    def _truthy(value):
        if value is None:
            return False
        if isinstance(value, bool):
            return value
        return bool(value)


def _to_str(value):
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "null"
    return str(value)
