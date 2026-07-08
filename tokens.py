"""
tokens.py — Token type definitions for NovaScript.
"""

from enum import Enum, auto


class TT(Enum):
    # Literals
    NUMBER = auto()
    FLOAT = auto()
    STRING = auto()
    IDENTIFIER = auto()
    TRUE = auto()
    FALSE = auto()

    # Keywords
    LET = auto()
    FUNC = auto()
    RETURN = auto()
    IF = auto()
    ELSE = auto()
    REPEAT = auto()
    WHILE = auto()
    FOR = auto()
    IN = auto()
    SWITCH = auto()
    CASE = auto()
    DEFAULT = auto()
    IMPORT = auto()
    BREAK = auto()
    CONTINUE = auto()
    NULL = auto()

    # Operators
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    PERCENT = auto()
    EQ = auto()          # =
    EQEQ = auto()         # ==
    NEQ = auto()          # !=
    LT = auto()           # <
    GT = auto()           # >
    LE = auto()           # <=
    GE = auto()           # >=
    AND = auto()          # &&
    OR = auto()           # ||
    NOT = auto()          # !
    PLUSEQ = auto()       # +=
    MINUSEQ = auto()      # -=

    # Punctuation
    LPAREN = auto()
    RPAREN = auto()
    LBRACE = auto()
    RBRACE = auto()
    LBRACKET = auto()
    RBRACKET = auto()
    COMMA = auto()
    COLON = auto()
    DOT = auto()

    NEWLINE = auto()
    EOF = auto()


KEYWORDS = {
    "let": TT.LET,
    "func": TT.FUNC,
    "return": TT.RETURN,
    "if": TT.IF,
    "else": TT.ELSE,
    "repeat": TT.REPEAT,
    "while": TT.WHILE,
    "for": TT.FOR,
    "in": TT.IN,
    "switch": TT.SWITCH,
    "case": TT.CASE,
    "default": TT.DEFAULT,
    "import": TT.IMPORT,
    "true": TT.TRUE,
    "false": TT.FALSE,
    "break": TT.BREAK,
    "continue": TT.CONTINUE,
    "null": TT.NULL,
}


class Token:
    __slots__ = ("type", "value", "line", "col")

    def __init__(self, type_, value, line, col):
        self.type = type_
        self.value = value
        self.line = line
        self.col = col

    def __repr__(self):
        return f"Token({self.type.name}, {self.value!r}, line={self.line})"
