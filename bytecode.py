"""
bytecode.py — Compiles a (subset of the) NovaScript AST into stack-machine
bytecode, executable by vm.py.

Supported in bytecode mode: variables, arithmetic/logic, print and other
built-ins, if/else, while, repeat, break/continue, user functions with
return, arrays and indexing.

Not supported in bytecode mode (fall back to the tree-walking interpreter
via `nova run` without --bytecode): switch, for-in, dictionaries, member
access, import, string interpolation of complex expressions.
This trade-off keeps the VM small enough to be readable while still
demonstrating real compiler/VM design.
"""

import ast_nodes as A


class Instr:
    __slots__ = ("op", "arg")

    def __init__(self, op, arg=None):
        self.op = op
        self.arg = arg

    def __repr__(self):
        return f"{self.op} {self.arg}" if self.arg is not None else self.op


class CompileError(Exception):
    pass


class BytecodeCompiler:
    def __init__(self):
        self.functions = {}  # name -> (params, code list)

    def compile_program(self, program):
        main_code = []
        for stmt in program.body:
            if isinstance(stmt, A.FuncDecl):
                self._compile_function(stmt)
            else:
                self._compile_stmt(stmt, main_code)
        main_code.append(Instr("HALT"))
        return main_code, self.functions

    def _compile_function(self, decl):
        code = []
        for stmt in decl.body.body:
            self._compile_stmt(stmt, code)
        code.append(Instr("PUSH", None))
        code.append(Instr("RETURN"))
        self.functions[decl.name] = (decl.params, code)

    # ---- statements ----
    def _compile_stmt(self, node, code):
        if isinstance(node, A.VarDecl):
            self._compile_expr(node.expr, code)
            code.append(Instr("STORE", node.name))
        elif isinstance(node, A.Assign):
            if node.op in ("+=", "-="):
                if not isinstance(node.target, A.Identifier):
                    raise CompileError("+=/-= on indexed targets is not supported in bytecode mode")
                code.append(Instr("LOAD", node.target.name))
                self._compile_expr(node.expr, code)
                code.append(Instr("BINOP", "+" if node.op == "+=" else "-"))
            else:
                self._compile_expr(node.expr, code)
            if isinstance(node.target, A.Identifier):
                code.append(Instr("STORE", node.target.name))
            elif isinstance(node.target, A.IndexExpr):
                self._compile_expr(node.target.obj, code)
                self._compile_expr(node.target.index, code)
                code.append(Instr("STORE_INDEX"))
            else:
                raise CompileError("Member assignment not supported in bytecode mode")
        elif isinstance(node, A.Block):
            for s in node.body:
                self._compile_stmt(s, code)
        elif isinstance(node, A.If):
            self._compile_expr(node.cond, code)
            jmp_false = Instr("JMP_IF_FALSE", None)
            code.append(jmp_false)
            for s in node.then_branch.body:
                self._compile_stmt(s, code)
            jmp_end = Instr("JMP", None)
            code.append(jmp_end)
            jmp_false.arg = len(code)
            if node.else_branch is not None:
                if isinstance(node.else_branch, A.If):
                    self._compile_stmt(node.else_branch, code)
                else:
                    for s in node.else_branch.body:
                        self._compile_stmt(s, code)
            jmp_end.arg = len(code)
        elif isinstance(node, A.While):
            loop_start = len(code)
            self._compile_expr(node.cond, code)
            jmp_false = Instr("JMP_IF_FALSE", None)
            code.append(jmp_false)
            breaks = []
            self._compile_loop_body(node.body.body, code, loop_start, breaks)
            code.append(Instr("JMP", loop_start))
            jmp_false.arg = len(code)
            for b in breaks:
                b.arg = len(code)
        elif isinstance(node, A.Repeat):
            self._compile_expr(node.count_expr, code)
            counter = f"__repeat_{id(node)}"
            code.append(Instr("STORE", counter))
            code.append(Instr("PUSH", 0))
            idx = f"__i_{id(node)}"
            code.append(Instr("STORE", idx))
            loop_start = len(code)
            code.append(Instr("LOAD", idx))
            code.append(Instr("LOAD", counter))
            code.append(Instr("BINOP", "<"))
            jmp_false = Instr("JMP_IF_FALSE", None)
            code.append(jmp_false)
            if node.var_name:
                code.append(Instr("LOAD", idx))
                code.append(Instr("STORE", node.var_name))
            breaks = []
            self._compile_loop_body(node.body.body, code, loop_start, breaks)
            code.append(Instr("LOAD", idx))
            code.append(Instr("PUSH", 1))
            code.append(Instr("BINOP", "+"))
            code.append(Instr("STORE", idx))
            code.append(Instr("JMP", loop_start))
            jmp_false.arg = len(code)
            for b in breaks:
                b.arg = len(code)
        elif isinstance(node, A.Return):
            if node.expr is not None:
                self._compile_expr(node.expr, code)
            else:
                code.append(Instr("PUSH", None))
            code.append(Instr("RETURN"))
        elif isinstance(node, A.Break):
            code.append(Instr("__BREAK_MARKER__"))
        elif isinstance(node, A.Continue):
            code.append(Instr("__CONTINUE_MARKER__"))
        elif isinstance(node, A.ExprStatement):
            self._compile_expr(node.expr, code)
            code.append(Instr("POP"))
        elif isinstance(node, (A.FuncDecl,)):
            self._compile_function(node)
        else:
            raise CompileError(f"'{type(node).__name__}' is not supported in bytecode mode")

    def _compile_loop_body(self, statements, code, loop_start, breaks):
        for s in statements:
            before = len(code)
            self._compile_stmt(s, code)
            # patch break/continue markers emitted inside this statement
            for i in range(before, len(code)):
                if code[i].op == "__BREAK_MARKER__":
                    j = Instr("JMP", None)
                    breaks.append(j)
                    code[i] = j
                elif code[i].op == "__CONTINUE_MARKER__":
                    code[i] = Instr("JMP", loop_start)

    # ---- expressions ----
    def _compile_expr(self, node, code):
        if isinstance(node, A.Literal):
            code.append(Instr("PUSH", node.value))
        elif isinstance(node, A.Identifier):
            code.append(Instr("LOAD", node.name))
        elif isinstance(node, A.ArrayLiteral):
            for e in node.elements:
                self._compile_expr(e, code)
            code.append(Instr("MAKE_ARRAY", len(node.elements)))
        elif isinstance(node, A.IndexExpr):
            self._compile_expr(node.obj, code)
            self._compile_expr(node.index, code)
            code.append(Instr("INDEX"))
        elif isinstance(node, A.UnaryOp):
            self._compile_expr(node.expr, code)
            code.append(Instr("UNARY", node.op))
        elif isinstance(node, A.BinOp):
            self._compile_expr(node.left, code)
            self._compile_expr(node.right, code)
            code.append(Instr("BINOP", node.op))
        elif isinstance(node, A.Call):
            if not isinstance(node.callee, A.Identifier):
                raise CompileError("Only direct function calls are supported in bytecode mode")
            for a in node.args:
                self._compile_expr(a, code)
            code.append(Instr("CALL", (node.callee.name, len(node.args))))
        else:
            raise CompileError(f"'{type(node).__name__}' is not supported in bytecode mode")


def compile_to_bytecode(program):
    compiler = BytecodeCompiler()
    main_code, functions = compiler.compile_program(program)
    return main_code, functions


def format_bytecode(code, indent=""):
    lines = []
    for i, instr in enumerate(code):
        lines.append(f"{indent}{i:>3}: {instr}")
    return "\n".join(lines)
