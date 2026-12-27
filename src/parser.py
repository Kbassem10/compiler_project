from .errors import LexicalError, ParseError
from .lexer import tokenize
from .parse_tree import LeafNode, ParseNode
from .token import Token
from .token_type import TokenType

SYNC_TOKENS = {
    TokenType.SEMICOLON,
    TokenType.RCUR,
    TokenType.IF,
    TokenType.WHILE,
    TokenType.FOR,
    TokenType.RETURN,
    TokenType.CLASS,
    TokenType.PUBLIC,
    TokenType.STATIC,
    TokenType.VOID,
    TokenType.INT,
    TokenType.FLOAT,
    TokenType.CHAR,
    TokenType.STRING_TYPE,
    TokenType.EOF,
}

BASE_TYPE_TOKENS = {
    TokenType.INT,
    TokenType.FLOAT,
    TokenType.CHAR,
    TokenType.STRING_TYPE,
}


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0
        self.errors: list[ParseError] = []

    def peek(self) -> Token: # Get the current token without advancing
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return self.tokens[-1]

    def peek_next(self) -> Token: # Get the next token without advancing
        if self.pos + 1 < len(self.tokens):
            return self.tokens[self.pos + 1]
        return self.tokens[-1]

    def is_at_end(self) -> bool: # Check if we've reached the end of the token list
        return self.peek().type is TokenType.EOF

    def advance(self) -> Token: # Move to the next token and return the current one
        tok = self.peek()
        if not self.is_at_end():
            self.pos += 1
        return tok

    def check(self, token_type: TokenType) -> bool: # Check if the current token matches the given type
        return self.peek().type is token_type

    def match(self, *token_types: TokenType) -> Token | None: # Check if the current token matches any of the given types and advance if it does
        if self.peek().type in token_types:
            return self.advance()
        return None

    # Expect the current token to match the given type
    def expect(self, token_type: TokenType, expected: str | None = None) -> LeafNode | None:
        if self.check(token_type):
            return LeafNode(self.advance())
        self.error(expected or token_type.value)
        return None

    # Report a syntax error for the expected token type and return a ParseError object
    def error(self, expected: str, tok: Token | None = None) -> ParseError:
        tok = tok or self.peek()
        found = "EOF" if tok.type is TokenType.EOF else tok.lexeme
        msg = (
            f"Syntax Error: Expected '{expected}' at line {tok.line}, "
            f"column {tok.column}, but found '{found}'."
        )
        err = ParseError(msg, tok.line, tok.column)
        self.errors.append(err)
        return err

    # Check if the given token is a base type like int, float, char, or string
    def is_base_type(self, tok: Token | None = None) -> bool:
        tok = tok or self.peek()
        if tok.type in BASE_TYPE_TOKENS:
            return True
        # "boolean", "true", and "false" all share TokenType.BOOLEAN in Phase 01
        return tok.type is TokenType.BOOLEAN and tok.lexeme == "boolean"

    # Check if the given token is a synchronization token
    def is_sync_token(self, tok: Token, extra_stop: set[TokenType] | None = None) -> bool:
        if tok.type in SYNC_TOKENS:
            return True
        if tok.type is TokenType.BOOLEAN and tok.lexeme == "boolean":
            return True
        if extra_stop and tok.type in extra_stop:
            return True
        return False

    # Synchronize the parser by advancing until a synchronization token is found
    # Means it check if the current token is teh token that closes the current start token and move until it finds it
    def synchronize(self, extra_stop: set[TokenType] | None = None) -> None:
        while not self.is_at_end():
            if self.check(TokenType.SEMICOLON):
                self.advance()
                return
            if self.is_sync_token(self.peek(), extra_stop):
                return
            self.advance()

    # Check if the given token can start a member declaration (field or method)
    def _is_member_start(self, tok: Token) -> bool:
        return (
            tok.type in (TokenType.PUBLIC, TokenType.STATIC, TokenType.VOID)
            or self.is_base_type(tok)
        )

    # Parse the entire program and return the root of the parse tree
    def parse_program(self) -> ParseNode:
        node = ParseNode("Program")
        if self.is_at_end():
            self.error("class")
            node.add(LeafNode(self.peek()))
            return node

        while not self.is_at_end(): # Parse all class declarations in the program
            if self.check(TokenType.CLASS):
                node.add(self.parse_class_decl())
            else:
                self.error("class")
                # Skip tokens until the next class declaration or EOF to recover from the error
                while not self.is_at_end() and not self.check(TokenType.CLASS):
                    self.advance()

        if self.check(TokenType.EOF):
            node.add(LeafNode(self.peek()))
        return node

    # Parse a class declaration and return the corresponding parse tree node
    def parse_class_decl(self) -> ParseNode:
        node = ParseNode("ClassDecl")
        cls_leaf = self.expect(TokenType.CLASS, "class")
        if cls_leaf:
            node.add(cls_leaf)

        name_leaf = self.expect(TokenType.IDENTIFIER, "identifier")
        if name_leaf:
            node.add(name_leaf)

        lcur = self.expect(TokenType.LCUR, "{")
        if lcur:
            node.add(lcur)
        # If the next token is not a member start or '}', synchronize to find the next '{'
        elif not self._is_member_start(self.peek()) and not self.check(TokenType.RCUR):
            self.synchronize({TokenType.LCUR})
            if self.check(TokenType.LCUR):
                node.add(LeafNode(self.advance()))

        node.add(self.parse_member_list())

        rcur = self.expect(TokenType.RCUR, "}")
        if rcur:
            node.add(rcur)
        return node
    # Parse a list of member declarations (fields and methods) within a class
    def parse_member_list(self) -> ParseNode:
        node = ParseNode("MemberList")
        while not self.is_at_end() and not self.check(TokenType.RCUR):
            if self.check(TokenType.CLASS):
                # Likely missing '}' before the next class declaration
                break
            if self._is_member_start(self.peek()):
                node.add(self.parse_member())
            else:
                self.error("member declaration")
                # Skip the bad token first, or synchronize() could stop on it forever
                self.advance()
                self.synchronize()
        return node

    def parse_member(self) -> ParseNode:
        member = ParseNode("Member")
        modifiers = self.parse_modifiers()

        if self.check(TokenType.VOID): #if the member is a method with a void return type, parse it accordingly
            ret_type = ParseNode("ReturnType")
            ret_type.add(LeafNode(self.advance()))
            member.add(self._finish_method_decl(modifiers, ret_type))
            return member

        type_node = self.parse_type()

        if self.check(TokenType.MAIN): #if the member is a method with a main return type, parse it accordingly
            ret_type = ParseNode("ReturnType")
            ret_type.add(type_node)
            name_node = ParseNode("MethodName")
            name_node.add(LeafNode(self.advance()))
            member.add(self._finish_method_decl(modifiers, ret_type, name_node))
            return member

        ident_leaf = self.expect(TokenType.IDENTIFIER, "identifier") # Expect an identifier for the method name
        if self.check(TokenType.LPAR): #if the member is a method with a return type, parse it accordingly
            ret_type = ParseNode("ReturnType")
            ret_type.add(type_node)
            name_node = ParseNode("MethodName")
            if ident_leaf:
                name_node.add(ident_leaf)
            member.add(self._finish_method_decl(modifiers, ret_type, name_node))
            return member

        member.add(self._finish_field_decl(modifiers, type_node, ident_leaf))
        return member

    def _finish_field_decl(
        self,
        modifiers: ParseNode,
        type_node: ParseNode,
        ident_leaf: LeafNode | None,
    ) -> ParseNode:
        field = ParseNode("FieldDecl")
        field.add(modifiers)
        field.add(type_node)
        if ident_leaf:
            field.add(ident_leaf)

        if self.check(TokenType.ASSIGN):
            field.add(LeafNode(self.advance()))
            field.add(self.parse_expression()) #ali part

        semi = self.expect(TokenType.SEMICOLON, ";")
        if semi:
            field.add(semi)
        else:
            self.synchronize()
        return field

    def _finish_method_decl(
        self,
        modifiers: ParseNode,
        ret_type: ParseNode,
        name_node: ParseNode | None = None,
    ) -> ParseNode:
        method = ParseNode("MethodDecl")
        method.add(modifiers)
        method.add(ret_type)

        if name_node is None:
            name_node = self.parse_method_name()
        method.add(name_node)

        lpar = self.expect(TokenType.LPAR, "(")
        if lpar:
            method.add(lpar)

        method.add(self.parse_param_list())

        rpar = self.expect(TokenType.RPAR, ")")
        if rpar:
            method.add(rpar)

        method.add(self.parse_block()) #mahmoud part
        return method

    def parse_modifiers(self) -> ParseNode:
        node = ParseNode("Modifiers")
        while self.check(TokenType.PUBLIC) or self.check(TokenType.STATIC):
            node.add(LeafNode(self.advance()))
        return node

    def parse_type(self) -> ParseNode:
        node = ParseNode("Type")
        base = ParseNode("BaseType")
        if self.is_base_type(self.peek()):
            base.add(LeafNode(self.advance()))
        else:
            self.error("type")
        node.add(base)

        if self.check(TokenType.LSQU):
            node.add(LeafNode(self.advance()))
            rsqu = self.expect(TokenType.RSQU, "]")
            if rsqu:
                node.add(rsqu)
        return node

    def parse_return_type(self) -> ParseNode:
        node = ParseNode("ReturnType")
        if self.check(TokenType.VOID):
            node.add(LeafNode(self.advance()))
        else:
            node.add(self.parse_type())
        return node

    def parse_method_name(self) -> ParseNode:
        node = ParseNode("MethodName")
        if self.check(TokenType.MAIN) or self.check(TokenType.IDENTIFIER):
            node.add(LeafNode(self.advance()))
        else:
            self.error("identifier")
        return node

    def parse_param_list(self) -> ParseNode:
        node = ParseNode("ParamList")
        if self.is_base_type(self.peek()):
            node.add(self.parse_param())
            while self.check(TokenType.COMMA):
                node.add(LeafNode(self.advance()))
                node.add(self.parse_param())
        return node

    def parse_param(self) -> ParseNode:
        node = ParseNode("Param")
        node.add(self.parse_type())
        ident = self.expect(TokenType.IDENTIFIER, "identifier")
        if ident:
            node.add(ident)
        return node

    #mahmoud
    def parse_block(self) -> ParseNode:
        try:
            from .parser_statements import parse_block as _parse_block

            return _parse_block(self)
        except ImportError:
            return self._fallback_block()

    #ali
    def parse_expression(self) -> ParseNode:
        try:
            from .parser_expressions import parse_expression as _parse_expression

            return _parse_expression(self)
        except ImportError:
            return self._fallback_expression()

    def _fallback_block(self) -> ParseNode:
        # Temporary placeholder until P2-2 (src/parser_statements.py) is added
        block = ParseNode("Block")
        lcur = self.expect(TokenType.LCUR, "{")
        if not lcur:
            return block
        block.add(lcur)
        depth = 1
        while not self.is_at_end() and depth > 0:
            if self.check(TokenType.LCUR):
                depth += 1
                block.add(LeafNode(self.advance()))
            elif self.check(TokenType.RCUR):
                depth -= 1
                block.add(LeafNode(self.advance()))
            else:
                block.add(LeafNode(self.advance()))
        if depth > 0:
            self.error("}")
        return block

    def _fallback_expression(self) -> ParseNode:
        # Temporary placeholder until P2-3 (src/parser_expressions.py) is added
        expr = ParseNode("Expression")
        tok = self.peek()
        if tok.type in (TokenType.NUMBER, TokenType.STRING, TokenType.IDENTIFIER) or (
            tok.type is TokenType.BOOLEAN and tok.lexeme in ("true", "false")
        ):
            expr.add(LeafNode(self.advance()))
        else:
            self.error("expression")
        return expr


def parse(source: str) -> tuple[ParseNode, list[LexicalError], list[ParseError]]:
    tokens, lex_errors, _ = tokenize(source)
    parser = Parser(tokens)
    tree = parser.parse_program()
    return tree, lex_errors, parser.errors
