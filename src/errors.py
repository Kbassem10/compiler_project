from dataclasses import dataclass


@dataclass(frozen=True)
class LexicalError:
    message: str
    line: int
    column: int

    def __repr__(self) -> str:
        return f'LexicalError("{self.message}", line={self.line}, column={self.column})'


@dataclass(frozen=True)
class ParseError:
    message: str
    line: int
    column: int

    def __repr__(self) -> str:
        return f'ParseError("{self.message}", line={self.line}, column={self.column})'


@dataclass(frozen=True)
class SemanticError:
    message: str
    line: int
    column: int

    def __repr__(self) -> str:
        return f'SemanticError("{self.message}", line={self.line}, column={self.column})'
