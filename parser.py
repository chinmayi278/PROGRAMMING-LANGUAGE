"""
parser.py — Recursive-descent parser: tokens -> AST.
"""

from tokens import TT
from errors import ParserError, unexpected_token
import ast_nodes as A


class Parser:
    def __init__(self, tokens, source_lines=None):
        self.tokens = tokens
        self.pos = 0
        self.source_lines = source_lines or []

    # ---- token helpers ----
    def cur(self):
        return self.tokens[self.pos]

    def peek(self, offset=1):
        i = self.pos + offset
        return self.tokens[i] if i < len(self.tokens) else self.tokens[-1]

    def at(self, type_):
        return self.cur().type == type_

    def advance(self):
        tok = self.cur()
        if tok.type != TT.EOF:
            self.pos += 1
        return tok

    def _src_line(self, line):
        if line and 1 <= line <= len(self.source_lines):
            return self.source_lines[line - 1]
        return None

    def expect(self, type_, what=None):
        if not self.at(type_):
            raise unexpected_token(self.cur(), expected=what or type_.name,
                                    source_line=self._src_line(self.cur().line))
        return self.advance()

    def error(self, msg, hint=None):
        tok = self.cur()
        raise ParserError(msg, line=tok.line, hint=hint, source_line=self._src_line(tok.line))

    # ---- entry point ----
    def parse_program(self):
        body = []
        while not self.at(TT.EOF):
            body.append(self.statement())
        return A.Program(body)

    def block(self):
        self.expect(TT.LBRACE, "'{'")
        stmts = []
        while not self.at(TT.RBRACE) and not self.at(TT.EOF):
            stmts.append(self.statement())
        self.expect(TT.RBRACE, "'}'")
        return A.Block(stmts)

    # ---- statements ----
    def statement(self):
        tok = self.cur()
        if tok.type == TT.LET:
            return self.var_decl()
        if tok.type == TT.FUNC:
            return self.func_decl()
        if tok.type == TT.IF:
            return self.if_stmt()
        if tok.type == TT.REPEAT:
            return self.repeat_stmt()
        if tok.type == TT.WHILE:
            return self.while_stmt()
        if tok.type == TT.FOR:
            return self.for_stmt()
        if tok.type == TT.SWITCH:
            return self.switch_stmt()
        if tok.type == TT.RETURN:
            return self.return_stmt()
        if tok.type == TT.BREAK:
            self.advance()
            return A.Break(line=tok.line)
        if tok.type == TT.CONTINUE:
            self.advance()
            return A.Continue(line=tok.line)
        if tok.type == TT.IMPORT:
            self.advance()
            name = self.expect(TT.IDENTIFIER, "module name").value
            return A.Import(name, line=tok.line)
        return self.expr_or_assign_stmt()

    def var_decl(self):
        tok = self.advance()  # let
        name = self.expect(TT.IDENTIFIER, "a variable name").value
        self.expect(TT.EQ, "'='")
        expr = self.expression()
        return A.VarDecl(name, expr, line=tok.line)

    def func_decl(self):
        tok = self.advance()  # func
        name = self.expect(TT.IDENTIFIER, "a function name").value
        self.expect(TT.LPAREN, "'('")
        params = []
        if not self.at(TT.RPAREN):
            params.append(self.expect(TT.IDENTIFIER, "a parameter name").value)
            while self.at(TT.COMMA):
                self.advance()
                params.append(self.expect(TT.IDENTIFIER, "a parameter name").value)
        self.expect(TT.RPAREN, "')'")
        body = self.block()
        return A.FuncDecl(name, params, body, line=tok.line)

    def if_stmt(self):
        tok = self.advance()  # if
        cond = self.expression()
        then_b = self.block()
        else_b = None
        if self.at(TT.ELSE):
            self.advance()
            if self.at(TT.IF):
                else_b = self.if_stmt()
            else:
                else_b = self.block()
        return A.If(cond, then_b, else_b, line=tok.line)

    def repeat_stmt(self):
        tok = self.advance()  # repeat
        count_expr = self.expression()
        var_name = None
        if self.at(TT.IDENTIFIER) and self.cur().value == "as":
            # 'repeat 5 as i { }' style loop variable (extension)
            self.advance()
            var_name = self.expect(TT.IDENTIFIER).value
        body = self.block()
        return A.Repeat(count_expr, body, var_name=var_name, line=tok.line)

    def while_stmt(self):
        tok = self.advance()  # while
        cond = self.expression()
        body = self.block()
        return A.While(cond, body, line=tok.line)

    def for_stmt(self):
        tok = self.advance()  # for
        var_name = self.expect(TT.IDENTIFIER, "a loop variable").value
        self.expect(TT.IN, "'in'")
        iterable = self.expression()
        body = self.block()
        return A.ForIn(var_name, iterable, body, line=tok.line)

    def switch_stmt(self):
        tok = self.advance()  # switch
        expr = self.expression()
        self.expect(TT.LBRACE, "'{'")
        cases = []
        default_body = None
        while self.at(TT.CASE) or self.at(TT.DEFAULT):
            if self.at(TT.CASE):
                self.advance()
                val = self.expression()
                self.expect(TT.COLON, "':'")
                body = []
                while not self.at(TT.CASE) and not self.at(TT.DEFAULT) and not self.at(TT.RBRACE):
                    body.append(self.statement())
                cases.append(A.SwitchCase(val, body))
            else:
                self.advance()
                self.expect(TT.COLON, "':'")
                body = []
                while not self.at(TT.CASE) and not self.at(TT.DEFAULT) and not self.at(TT.RBRACE):
                    body.append(self.statement())
                default_body = body
        self.expect(TT.RBRACE, "'}'")
        return A.Switch(expr, cases, default_body, line=tok.line)

    def return_stmt(self):
        tok = self.advance()  # return
        expr = None
        if not self.at(TT.RBRACE):
            expr = self.expression()
        return A.Return(expr, line=tok.line)

    def expr_or_assign_stmt(self):
        tok = self.cur()
        expr = self.expression()
        if self.at(TT.EQ) or self.at(TT.PLUSEQ) or self.at(TT.MINUSEQ):
            op_tok = self.advance()
            value = self.expression()
            op = {"=": "=", "+=": "+=", "-=": "-="}[op_tok.value]
            self._check_assign_target(expr)
            return A.Assign(expr, value, op=op, line=tok.line)
        return A.ExprStatement(expr, line=tok.line)

    def _check_assign_target(self, expr):
        if not isinstance(expr, (A.Identifier, A.IndexExpr, A.MemberAccess)):
            self.error("Invalid assignment target",
                       hint="You can only assign to a variable, array[index], or dict.key")

    # ---- expressions (precedence climbing) ----
    def expression(self):
        return self.logic_or()

    def logic_or(self):
        left = self.logic_and()
        while self.at(TT.OR):
            op = self.advance()
            right = self.logic_and()
            left = A.BinOp(left, "||", right, line=op.line)
        return left

    def logic_and(self):
        left = self.equality()
        while self.at(TT.AND):
            op = self.advance()
            right = self.equality()
            left = A.BinOp(left, "&&", right, line=op.line)
        return left

    def equality(self):
        left = self.comparison()
        while self.at(TT.EQEQ) or self.at(TT.NEQ):
            op = self.advance()
            right = self.comparison()
            left = A.BinOp(left, op.value, right, line=op.line)
        return left

    def comparison(self):
        left = self.term()
        while self.cur().type in (TT.LT, TT.GT, TT.LE, TT.GE):
            op = self.advance()
            right = self.term()
            left = A.BinOp(left, op.value, right, line=op.line)
        return left

    def term(self):
        left = self.factor()
        while self.cur().type in (TT.PLUS, TT.MINUS):
            op = self.advance()
            right = self.factor()
            left = A.BinOp(left, op.value, right, line=op.line)
        return left

    def factor(self):
        left = self.unary()
        while self.cur().type in (TT.STAR, TT.SLASH, TT.PERCENT):
            op = self.advance()
            right = self.unary()
            left = A.BinOp(left, op.value, right, line=op.line)
        return left

    def unary(self):
        if self.cur().type in (TT.MINUS, TT.NOT):
            op = self.advance()
            expr = self.unary()
            return A.UnaryOp(op.value, expr, line=op.line)
        return self.call_or_postfix()

    def call_or_postfix(self):
        expr = self.primary()
        while True:
            if self.at(TT.LPAREN):
                tok = self.advance()
                args = []
                if not self.at(TT.RPAREN):
                    args.append(self.expression())
                    while self.at(TT.COMMA):
                        self.advance()
                        args.append(self.expression())
                self.expect(TT.RPAREN, "')'")
                expr = A.Call(expr, args, line=tok.line)
            elif self.at(TT.LBRACKET):
                tok = self.advance()
                idx = self.expression()
                self.expect(TT.RBRACKET, "']'")
                expr = A.IndexExpr(expr, idx, line=tok.line)
            elif self.at(TT.DOT):
                tok = self.advance()
                prop = self.expect(TT.IDENTIFIER, "a property name").value
                expr = A.MemberAccess(expr, prop, line=tok.line)
            else:
                break
        return expr

    def primary(self):
        tok = self.cur()

        if tok.type == TT.NUMBER or tok.type == TT.FLOAT:
            self.advance()
            return A.Literal(tok.value, line=tok.line)

        if tok.type == TT.STRING:
            self.advance()
            return A.Literal(tok.value, line=tok.line)  # interpolation resolved at runtime

        if tok.type == TT.TRUE:
            self.advance()
            return A.Literal(True, line=tok.line)

        if tok.type == TT.FALSE:
            self.advance()
            return A.Literal(False, line=tok.line)

        if tok.type == TT.NULL:
            self.advance()
            return A.Literal(None, line=tok.line)

        if tok.type == TT.IDENTIFIER:
            self.advance()
            return A.Identifier(tok.value, line=tok.line)

        if tok.type == TT.LPAREN:
            self.advance()
            expr = self.expression()
            self.expect(TT.RPAREN, "')'")
            return expr

        if tok.type == TT.LBRACKET:
            self.advance()
            elements = []
            if not self.at(TT.RBRACKET):
                elements.append(self.expression())
                while self.at(TT.COMMA):
                    self.advance()
                    elements.append(self.expression())
            self.expect(TT.RBRACKET, "']'")
            return A.ArrayLiteral(elements, line=tok.line)

        if tok.type == TT.LBRACE:
            self.advance()
            pairs = []
            if not self.at(TT.RBRACE):
                pairs.append(self._dict_pair())
                while self.at(TT.COMMA):
                    self.advance()
                    pairs.append(self._dict_pair())
            self.expect(TT.RBRACE, "'}'")
            return A.DictLiteral(pairs, line=tok.line)

        raise unexpected_token(tok, source_line=self._src_line(tok.line))

    def _dict_pair(self):
        key_tok = self.cur()
        if key_tok.type == TT.STRING:
            self.advance()
            key = A.Literal(key_tok.value, line=key_tok.line)
        elif key_tok.type == TT.IDENTIFIER:
            self.advance()
            key = A.Literal(key_tok.value, line=key_tok.line)
        else:
            raise unexpected_token(key_tok, expected="a dictionary key",
                                    source_line=self._src_line(key_tok.line))
        self.expect(TT.COLON, "':'")
        value = self.expression()
        return (key, value)


def parse(tokens, source_lines=None):
    return Parser(tokens, source_lines).parse_program()
