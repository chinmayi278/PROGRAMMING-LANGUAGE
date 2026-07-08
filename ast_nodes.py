"""
ast_nodes.py — AST node classes for NovaScript.

Every node knows how to render itself as a dict (for JSON export / visual AST)
and has a `line` attribute for error reporting.
"""


class Node:
    line = None

    def to_dict(self):
        d = {"type": self.__class__.__name__}
        for k, v in self.__dict__.items():
            d[k] = _serialize(v)
        return d

    def __repr__(self):
        return f"{self.__class__.__name__}({self.__dict__})"


def _serialize(v):
    if isinstance(v, Node):
        return v.to_dict()
    if isinstance(v, list):
        return [_serialize(x) for x in v]
    return v


class Program(Node):
    def __init__(self, body):
        self.body = body


class Block(Node):
    def __init__(self, statements):
        self.body = statements


class VarDecl(Node):
    def __init__(self, name, expr, line=None):
        self.name = name
        self.expr = expr
        self.line = line


class Assign(Node):
    def __init__(self, target, expr, op="=", line=None):
        self.target = target   # Identifier, IndexExpr, or MemberAccess
        self.expr = expr
        self.op = op
        self.line = line


class FuncDecl(Node):
    def __init__(self, name, params, body, line=None):
        self.name = name
        self.params = params
        self.body = body
        self.line = line


class Return(Node):
    def __init__(self, expr, line=None):
        self.expr = expr
        self.line = line


class If(Node):
    def __init__(self, cond, then_branch, else_branch=None, line=None):
        self.cond = cond
        self.then_branch = then_branch
        self.else_branch = else_branch
        self.line = line


class Repeat(Node):
    def __init__(self, count_expr, body, var_name=None, line=None):
        self.count_expr = count_expr
        self.body = body
        self.var_name = var_name  # optional loop variable, e.g. repeat 5 as i {}
        self.line = line


class While(Node):
    def __init__(self, cond, body, line=None):
        self.cond = cond
        self.body = body
        self.line = line


class ForIn(Node):
    def __init__(self, var_name, iterable, body, line=None):
        self.var_name = var_name
        self.iterable = iterable
        self.body = body
        self.line = line


class SwitchCase(Node):
    def __init__(self, value, body):
        self.value = value
        self.body = body


class Switch(Node):
    def __init__(self, expr, cases, default_body=None, line=None):
        self.expr = expr
        self.cases = cases              # list of SwitchCase
        self.default_body = default_body
        self.line = line


class Break(Node):
    def __init__(self, line=None):
        self.line = line


class Continue(Node):
    def __init__(self, line=None):
        self.line = line


class Import(Node):
    def __init__(self, name, line=None):
        self.name = name
        self.line = line


class ExprStatement(Node):
    def __init__(self, expr, line=None):
        self.expr = expr
        self.line = line


# ---- Expressions ----

class Literal(Node):
    def __init__(self, value, line=None):
        self.value = value
        self.line = line


class Identifier(Node):
    def __init__(self, name, line=None):
        self.name = name
        self.line = line


class ArrayLiteral(Node):
    def __init__(self, elements, line=None):
        self.elements = elements
        self.line = line


class DictLiteral(Node):
    def __init__(self, pairs, line=None):
        self.pairs = pairs  # list of (key_expr, value_expr)
        self.line = line


class IndexExpr(Node):
    def __init__(self, obj, index, line=None):
        self.obj = obj
        self.index = index
        self.line = line


class MemberAccess(Node):
    def __init__(self, obj, prop, line=None):
        self.obj = obj
        self.prop = prop
        self.line = line


class BinOp(Node):
    def __init__(self, left, op, right, line=None):
        self.left = left
        self.op = op
        self.right = right
        self.line = line


class UnaryOp(Node):
    def __init__(self, op, expr, line=None):
        self.op = op
        self.expr = expr
        self.line = line


class Call(Node):
    def __init__(self, callee, args, line=None):
        self.callee = callee
        self.args = args
        self.line = line
