"""
errors.py — Friendly, line-specific error reporting for NovaScript.

Instead of a bare "Syntax Error", NovaError produces output like:

    Line 8: Unexpected token '}'
    Hint: Did you forget to close an 'if' statement?
"""


class NovaError(Exception):
    """Base class for all NovaScript errors."""

    kind = "Error"

    def __init__(self, message, line=None, hint=None, source_line=None):
        self.message = message
        self.line = line
        self.hint = hint
        self.source_line = source_line
        super().__init__(self.format())

    def format(self):
        parts = [f"{self.kind}:"]
        if self.line is not None:
            parts.append(f"Line {self.line}:")
        parts.append(self.message)
        out = " ".join(parts)
        if self.source_line:
            out += f"\n    {self.source_line.strip()}"
        if self.hint:
            out += f"\nHint: {self.hint}"
        return out

    def __str__(self):
        return self.format()


class LexerError(NovaError):
    kind = "Lexer Error"


class ParserError(NovaError):
    kind = "Syntax Error"


class SemanticError(NovaError):
    kind = "Semantic Error"


class RuntimeErrorNova(NovaError):
    kind = "Runtime Error"


# ---- Helper factories for common, well-worded messages ----

def unexpected_token(tok, expected=None, source_line=None):
    msg = f"Unexpected token '{_tok_text(tok)}'"
    hint = None
    if expected:
        msg += f", expected {expected}"
    if _tok_text(tok) == "}":
        hint = "Did you forget to close an 'if', 'while', 'repeat', or 'func' block?"
    elif _tok_text(tok) == "EOF":
        hint = "The file ended unexpectedly — check for an unclosed '{' or '('."
    return ParserError(msg, line=getattr(tok, "line", None), hint=hint, source_line=source_line)


def _tok_text(tok):
    from tokens import TT
    if tok.type == TT.EOF:
        return "EOF"
    return str(tok.value)
