from dataclasses import dataclass, field

from .token import Token


@dataclass
class LeafNode:
    token: Token
    inferred_type: str | None = None
    symbol_ref: str | None = None


@dataclass
class ParseNode:
    rule: str
    children: list["ParseNode | LeafNode"] = field(default_factory=list)
    inferred_type: str | None = None
    symbol_ref: str | None = None

    def add(self, child: "ParseNode | LeafNode") -> "ParseNode | LeafNode":
        self.children.append(child)
        return child

    def first_token(self) -> Token | None:
        for child in self.children:
            if isinstance(child, LeafNode):
                return child.token
            tok = child.first_token()
            if tok is not None:
                return tok
        return None
