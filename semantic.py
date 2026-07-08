"""
semantic.py — Semantic analysis pass.

Walks the AST before execution to catch mistakes early:
  * use of undeclared variables
  * calling undefined functions
  * wrong number of arguments to a user-defined function
  * 'return' outside a function
  * 'break' / 'continue' outside a loop

Builds a symbol table that debug mode can print.
"""

import ast_nodes as A
from errors import SemanticError

BUILTIN_FUNCS = {
    "print": None, "input": None, "length": 1, "sort": 1, "random": None,
    "time": 0, "sqrt": 1, "read": 1, "range": None, "type": 1, "append": 2,
    "keys": 1, "values": 1, "str": 1, "int": 1, "float": 1, "upper": 1, "lower": 1,
}


class Scope:
    def __init__(self, parent=None, kind="block"):
        self.vars = {}
        self.parent = parent
        self.kind = kind  # 'global' | 'function' | 'block' | 'loop'

    def declare(self, name):
        self.vars[name] = True

    def resolve(self, name):
        s = self
        while s:
            if name in s.vars:
                return True
            s = s.parent
        return False

    def in_loop(self):
        s = self
        while s:
            if s.kind == "loop":
                return True
            if s.kind == "function":
                return False
            s = s.parent
        return False

    def in_function(self):
        s = self
        while s:
            if s.kind == "function":
                return True
            s = s.parent
        return False


class SemanticAnalyzer:
    def __init__(self):
        self.functions = {}  # name -> arity
        self.symbol_table_snapshot = {}

    def analyze(self, program):
        global_scope = Scope(kind="global")
        # first pass: hoist function declarations so calls can appear before defs
        for stmt in program.body:
            if isinstance(stmt, A.FuncDecl):
                self.functions[stmt.name] = len(stmt.params)
        self.visit_block(program.body, global_scope)
        self.symbol_table_snapshot = dict(global_scope.vars)
        return self.functions

    def visit_block(self, statements, scope):
        for stmt in statements:
            self.visit_stmt(stmt, scope)

    def visit_stmt(self, node, scope):
        if isinstance(node, A.VarDecl):
            self.visit_expr(node.expr, scope)
            scope.declare(node.name)

        elif isinstance(node, A.Assign):
            self.visit_expr(node.expr, scope)
            if isinstance(node.target, A.Identifier) and not scope.resolve(node.target.name):
                raise SemanticError(f"Assignment to undeclared variable '{node.target.name}'",
                                     line=node.line,
                                     hint=f"Did you forget 'let {node.target.name} = ...'?")
            self.visit_expr(node.target, scope)

        elif isinstance(node, A.FuncDecl):
            fn_scope = Scope(parent=scope, kind="function")
            for p in node.params:
                fn_scope.declare(p)
            self.visit_block(node.body.body, fn_scope)

        elif isinstance(node, A.If):
            self.visit_expr(node.cond, scope)
            self.visit_block(node.then_branch.body, Scope(parent=scope))
            if node.else_branch is not None:
                if isinstance(node.else_branch, A.If):
                    self.visit_stmt(node.else_branch, scope)
                else:
                    self.visit_block(node.else_branch.body, Scope(parent=scope))

        elif isinstance(node, A.Repeat):
            self.visit_expr(node.count_expr, scope)
            loop_scope = Scope(parent=scope, kind="loop")
            if node.var_name:
                loop_scope.declare(node.var_name)
            self.visit_block(node.body.body, loop_scope)

        elif isinstance(node, A.While):
            self.visit_expr(node.cond, scope)
            self.visit_block(node.body.body, Scope(parent=scope, kind="loop"))

        elif isinstance(node, A.ForIn):
            self.visit_expr(node.iterable, scope)
            loop_scope = Scope(parent=scope, kind="loop")
            loop_scope.declare(node.var_name)
            self.visit_block(node.body.body, loop_scope)

        elif isinstance(node, A.Switch):
            self.visit_expr(node.expr, scope)
            for case in node.cases:
                self.visit_expr(case.value, scope)
                self.visit_block(case.body, Scope(parent=scope))
            if node.default_body:
                self.visit_block(node.default_body, Scope(parent=scope))

        elif isinstance(node, A.Return):
            if not scope.in_function():
                raise SemanticError("'return' used outside of a function", line=node.line,
                                     hint="Move this return inside a 'func' block.")
            if node.expr is not None:
                self.visit_expr(node.expr, scope)

        elif isinstance(node, A.Break):
            if not scope.in_loop():
                raise SemanticError("'break' used outside of a loop", line=node.line)

        elif isinstance(node, A.Continue):
            if not scope.in_loop():
                raise SemanticError("'continue' used outside of a loop", line=node.line)

        elif isinstance(node, A.Import):
            pass  # resolved at runtime

        elif isinstance(node, A.ExprStatement):
            self.visit_expr(node.expr, scope)

        else:
            raise SemanticError(f"Unknown statement node: {node.__class__.__name__}", line=getattr(node, "line", None))

    def visit_expr(self, node, scope):
        if isinstance(node, A.Literal):
            return
        if isinstance(node, A.Identifier):
            if not scope.resolve(node.name):
                raise SemanticError(f"Undeclared variable '{node.name}'", line=node.line,
                                     hint=f"Did you forget 'let {node.name} = ...'?")
            return
        if isinstance(node, A.ArrayLiteral):
            for e in node.elements:
                self.visit_expr(e, scope)
            return
        if isinstance(node, A.DictLiteral):
            for k, v in node.pairs:
                self.visit_expr(v, scope)
            return
        if isinstance(node, A.IndexExpr):
            self.visit_expr(node.obj, scope)
            self.visit_expr(node.index, scope)
            return
        if isinstance(node, A.MemberAccess):
            self.visit_expr(node.obj, scope)
            return
        if isinstance(node, A.BinOp):
            self.visit_expr(node.left, scope)
            self.visit_expr(node.right, scope)
            return
        if isinstance(node, A.UnaryOp):
            self.visit_expr(node.expr, scope)
            return
        if isinstance(node, A.Call):
            if isinstance(node.callee, A.Identifier):
                name = node.callee.name
                if name in self.functions:
                    expected = self.functions[name]
                    if len(node.args) != expected:
                        raise SemanticError(
                            f"Function '{name}' expects {expected} argument(s) but got {len(node.args)}",
                            line=node.line)
                elif name in BUILTIN_FUNCS:
                    pass
                elif scope.resolve(name):
                    pass  # variable holding a callable value, allow at runtime
                else:
                    raise SemanticError(f"Call to undefined function '{name}'", line=node.line,
                                         hint="Check the spelling, or declare it with 'func'.")
            else:
                self.visit_expr(node.callee, scope)
            for a in node.args:
                self.visit_expr(a, scope)
            return
        raise SemanticError(f"Unknown expression node: {node.__class__.__name__}", line=getattr(node, "line", None))


def analyze(program):
    return SemanticAnalyzer().analyze(program)
