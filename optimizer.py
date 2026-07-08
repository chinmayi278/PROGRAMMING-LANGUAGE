"""
optimizer.py — Simple AST-level optimization passes.

  * Constant folding: 5 + 5 + 5        -> 15
  * Dead code elim.:  if false { ... } -> removed
                      if true  {A} else {B} -> A
"""

import ast_nodes as A

FOLDABLE_OPS = {"+", "-", "*", "/", "%", "==", "!=", "<", ">", "<=", ">=", "&&", "||"}


class Optimizer:
    def __init__(self):
        self.folds_applied = 0
        self.dead_branches_removed = 0

    def optimize_program(self, program):
        program.body = self.optimize_block(program.body)
        return program

    def optimize_block(self, statements):
        out = []
        for stmt in statements:
            new_stmt = self.optimize_stmt(stmt)
            if new_stmt is not None:
                out.append(new_stmt)
        return out

    def optimize_stmt(self, node):
        if isinstance(node, A.VarDecl):
            node.expr = self.fold(node.expr)
            return node
        if isinstance(node, A.Assign):
            node.expr = self.fold(node.expr)
            return node
        if isinstance(node, A.FuncDecl):
            node.body.body = self.optimize_block(node.body.body)
            return node
        if isinstance(node, A.If):
            node.cond = self.fold(node.cond)
            node.then_branch.body = self.optimize_block(node.then_branch.body)
            if node.else_branch is not None:
                if isinstance(node.else_branch, A.If):
                    node.else_branch = self.optimize_stmt(node.else_branch)
                else:
                    node.else_branch.body = self.optimize_block(node.else_branch.body)
            # dead-code elimination on literal conditions
            if isinstance(node.cond, A.Literal) and isinstance(node.cond.value, bool):
                self.dead_branches_removed += 1
                if node.cond.value:
                    return A.Block(node.then_branch.body) if len(node.then_branch.body) != 1 else node.then_branch.body[0] if False else _as_block(node.then_branch.body)
                else:
                    if node.else_branch is None:
                        return None
                    if isinstance(node.else_branch, A.If):
                        return node.else_branch
                    return _as_block(node.else_branch.body)
            return node
        if isinstance(node, A.Repeat):
            node.count_expr = self.fold(node.count_expr)
            node.body.body = self.optimize_block(node.body.body)
            return node
        if isinstance(node, A.While):
            node.cond = self.fold(node.cond)
            node.body.body = self.optimize_block(node.body.body)
            return node
        if isinstance(node, A.ForIn):
            node.iterable = self.fold(node.iterable)
            node.body.body = self.optimize_block(node.body.body)
            return node
        if isinstance(node, A.Switch):
            node.expr = self.fold(node.expr)
            for case in node.cases:
                case.value = self.fold(case.value)
                case.body = self.optimize_block(case.body)
            if node.default_body:
                node.default_body = self.optimize_block(node.default_body)
            return node
        if isinstance(node, A.Return):
            if node.expr is not None:
                node.expr = self.fold(node.expr)
            return node
        if isinstance(node, A.ExprStatement):
            node.expr = self.fold(node.expr)
            return node
        return node

    def fold(self, node):
        """Recursively fold constant sub-expressions."""
        if isinstance(node, A.BinOp):
            node.left = self.fold(node.left)
            node.right = self.fold(node.right)
            if (isinstance(node.left, A.Literal) and isinstance(node.right, A.Literal)
                    and isinstance(node.left.value, (int, float)) and not isinstance(node.left.value, bool)
                    and isinstance(node.right.value, (int, float)) and not isinstance(node.right.value, bool)
                    and node.op in FOLDABLE_OPS):
                try:
                    result = self._apply(node.op, node.left.value, node.right.value)
                except ZeroDivisionError:
                    return node
                self.folds_applied += 1
                return A.Literal(result, line=node.line)
            return node
        if isinstance(node, A.UnaryOp):
            node.expr = self.fold(node.expr)
            if isinstance(node.expr, A.Literal) and node.op == "-" and isinstance(node.expr.value, (int, float)):
                self.folds_applied += 1
                return A.Literal(-node.expr.value, line=node.line)
            return node
        if isinstance(node, A.ArrayLiteral):
            node.elements = [self.fold(e) for e in node.elements]
            return node
        if isinstance(node, A.Call):
            node.args = [self.fold(a) for a in node.args]
            return node
        if isinstance(node, A.IndexExpr):
            node.obj = self.fold(node.obj)
            node.index = self.fold(node.index)
            return node
        return node

    @staticmethod
    def _apply(op, a, b):
        if op == "+": return a + b
        if op == "-": return a - b
        if op == "*": return a * b
        if op == "/":
            result = a / b
            return int(result) if (isinstance(a, int) and isinstance(b, int) and a % b == 0) else result
        if op == "%": return a % b
        if op == "==": return a == b
        if op == "!=": return a != b
        if op == "<": return a < b
        if op == ">": return a > b
        if op == "<=": return a <= b
        if op == ">=": return a >= b
        if op == "&&": return bool(a) and bool(b)
        if op == "||": return bool(a) or bool(b)
        raise ValueError(op)


def _as_block(statements):
    return A.Block(statements)


def optimize(program):
    opt = Optimizer()
    opt.optimize_program(program)
    return program, opt
