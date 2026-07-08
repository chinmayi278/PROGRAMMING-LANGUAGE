"""
lexer.py — Hand-written scanner that turns NovaScript source text into tokens.
"""

from tokens import Token, TT, KEYWORDS
from errors import LexerError

SIMPLE_TOKENS = {
    "+": TT.PLUS, "-": TT.MINUS, "*": TT.STAR, "/": TT.SLASH, "%": TT.PERCENT,
    "(": TT.LPAREN, ")": TT.RPAREN, "{": TT.LBRACE, "}": TT.RBRACE,
    "[": TT.LBRACKET, "]": TT.RBRACKET, ",": TT.COMMA, ":": TT.COLON, ".": TT.DOT,
}


class Lexer:
    def __init__(self, source):
        self.src = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens = []

    def error(self, msg, hint=None):
        raise LexerError(msg, line=self.line, hint=hint)

    def peek(self, offset=0):
        i = self.pos + offset
        return self.src[i] if i < len(self.src) else ""

    def advance(self):
        ch = self.src[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def add(self, type_, value):
        self.tokens.append(Token(type_, value, self.line, self.col))

    def tokenize(self):
        while self.pos < len(self.src):
            ch = self.peek()

            # whitespace (not newline)
            if ch in " \t\r":
                self.advance()
                continue

            if ch == "\n":
                self.advance()
                continue

            # comments
            if ch == "#":
                while self.pos < len(self.src) and self.peek() != "\n":
                    self.advance()
                continue

            if ch == "/" and self.peek(1) == "*":
                self.advance(); self.advance()
                while self.pos < len(self.src) and not (self.peek() == "*" and self.peek(1) == "/"):
                    self.advance()
                if self.pos >= len(self.src):
                    self.error("Unterminated block comment", hint="Add '*/' to close the comment.")
                self.advance(); self.advance()
                continue

            # strings
            if ch == '"':
                self.read_string()
                continue

            # numbers
            if ch.isdigit():
                self.read_number()
                continue

            # identifiers / keywords
            if ch.isalpha() or ch == "_":
                self.read_identifier()
                continue

            # two-char operators
            two = ch + self.peek(1)
            if two == "==":
                self.advance(); self.advance(); self.add(TT.EQEQ, "=="); continue
            if two == "!=":
                self.advance(); self.advance(); self.add(TT.NEQ, "!="); continue
            if two == "<=":
                self.advance(); self.advance(); self.add(TT.LE, "<="); continue
            if two == ">=":
                self.advance(); self.advance(); self.add(TT.GE, ">="); continue
            if two == "&&":
                self.advance(); self.advance(); self.add(TT.AND, "&&"); continue
            if two == "||":
                self.advance(); self.advance(); self.add(TT.OR, "||"); continue
            if two == "+=":
                self.advance(); self.advance(); self.add(TT.PLUSEQ, "+="); continue
            if two == "-=":
                self.advance(); self.advance(); self.add(TT.MINUSEQ, "-="); continue

            if ch == "=":
                self.advance(); self.add(TT.EQ, "="); continue
            if ch == "<":
                self.advance(); self.add(TT.LT, "<"); continue
            if ch == ">":
                self.advance(); self.add(TT.GT, ">"); continue
            if ch == "!":
                self.advance(); self.add(TT.NOT, "!"); continue

            if ch in SIMPLE_TOKENS:
                self.advance()
                self.add(SIMPLE_TOKENS[ch], ch)
                continue

            self.error(f"Unexpected character '{ch}'")

        self.add(TT.EOF, None)
        return self.tokens

    def read_string(self):
        start_line = self.line
        self.advance()  # skip opening quote
        chars = []
        while self.pos < len(self.src) and self.peek() != '"':
            c = self.advance()
            if c == "\\":
                nxt = self.advance()
                escapes = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}
                chars.append(escapes.get(nxt, nxt))
            else:
                chars.append(c)
        if self.pos >= len(self.src):
            self.error("Unterminated string literal", hint="Add a closing '\"'.")
        self.advance()  # skip closing quote
        self.tokens.append(Token(TT.STRING, "".join(chars), start_line, self.col))

    def read_number(self):
        start = self.pos
        is_float = False
        while self.peek().isdigit():
            self.advance()
        if self.peek() == "." and self.peek(1).isdigit():
            is_float = True
            self.advance()
            while self.peek().isdigit():
                self.advance()
        text = self.src[start:self.pos]
        if is_float:
            self.add(TT.FLOAT, float(text))
        else:
            self.add(TT.NUMBER, int(text))

    def read_identifier(self):
        start = self.pos
        while self.peek().isalnum() or self.peek() == "_":
            self.advance()
        text = self.src[start:self.pos]
        if text in KEYWORDS:
            self.add(KEYWORDS[text], text)
        else:
            self.add(TT.IDENTIFIER, text)


def tokenize(source):
    return Lexer(source).tokenize()
