"""
ast_view.py — Renders a readable indented tree of the AST, e.g.:

Program
├── VarDecl(x)
├── If
│   ├── BinOp(>)
│   └── Block
└── Call(print)
"""

import ast_nodes as A


def _label(node):
    cls = node.__class__.__name__
    if isinstance(node, A.VarDecl):
        return f"VarDecl({node.name})"
    if isinstance(node, A.Assign):
        tgt = node.target.name if isinstance(node.target, A.Identifier) else "<expr>"
        return f"Assign({tgt} {node.op})"
    if isinstance(node, A.FuncDecl):
        return f"FuncDecl({node.name})"
    if isinstance(node, A.Identifier):
        return f"Identifier({node.name})"
    if isinstance(node, A.Literal):
        return f"Literal({node.value!r})"
    if isinstance(node, A.BinOp):
        return f"BinOp({node.op})"
    if isinstance(node, A.UnaryOp):
        return f"UnaryOp({node.op})"
    if isinstance(node, A.Call):
        callee = node.callee.name if isinstance(node.callee, A.Identifier) else "<expr>"
        return f"Call({callee})"
    return cls


def _children(node):
    kids = []
    if isinstance(node, A.Program):
        kids = node.body
    elif isinstance(node, A.Block):
        kids = node.body
    elif isinstance(node, A.VarDecl):
        kids = [node.expr]
    elif isinstance(node, A.Assign):
        kids = [node.target, node.expr]
    elif isinstance(node, A.FuncDecl):
        kids = [node.body]
    elif isinstance(node, A.If):
        kids = [node.cond, node.then_branch] + ([node.else_branch] if node.else_branch else [])
    elif isinstance(node, A.Repeat):
        kids = [node.count_expr, node.body]
    elif isinstance(node, A.While):
        kids = [node.cond, node.body]
    elif isinstance(node, A.ForIn):
        kids = [node.iterable, node.body]
    elif isinstance(node, A.Switch):
        kids = [node.expr]
        for c in node.cases:
            kids.append(c.value)
            kids.extend(c.body)
        if node.default_body:
            kids.extend(node.default_body)
    elif isinstance(node, A.Return):
        kids = [node.expr] if node.expr is not None else []
    elif isinstance(node, A.ExprStatement):
        kids = [node.expr]
    elif isinstance(node, A.BinOp):
        kids = [node.left, node.right]
    elif isinstance(node, A.UnaryOp):
        kids = [node.expr]
    elif isinstance(node, A.Call):
        kids = list(node.args)
    elif isinstance(node, A.ArrayLiteral):
        kids = list(node.elements)
    elif isinstance(node, A.IndexExpr):
        kids = [node.obj, node.index]
    elif isinstance(node, A.MemberAccess):
        kids = [node.obj]
    return [k for k in kids if k is not None]


def render(node, prefix="", is_last=True, is_root=True):
    lines = []
    connector = "" if is_root else ("└── " if is_last else "├── ")
    lines.append(prefix + connector + _label(node))
    child_prefix = prefix if is_root else prefix + ("    " if is_last else "│   ")
    kids = _children(node)
    for i, kid in enumerate(kids):
        last = i == len(kids) - 1
        lines.extend(render(kid, child_prefix, last, is_root=False))
    return lines


def render_tree(program):
    return "\n".join(render(program))
