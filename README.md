# Parsie

Generate a Pooka parser and a Markdown grammar specification from one TOML file.

Add Parsie as a dev dependency. Run `pooka run -m parsie init` to create
`.parsie/parsie.toml` and ignore it in Git. Edit the specification and run
`pooka run -m parsie` to write the parser and `spec.md`. Use
`--config path/to/parsie.toml` to select another file. `clean` removes
only Parsie-marked outputs. Run `pooka run -m parsie check` to validate the
grammar or `pooka run -m parsie generate --check` to detect stale output.

## Start with rules

```toml
[rules]
program = "items:value* -> Program"
value = [
  "number:IntLiteral -> Number",
  "LeftSquare label:Ident? values:value* RightSquare -> Group",
]
```

A capture such as `number:IntLiteral` names a field. An uppercase result
constructs a node, while a lowercase result returns an existing capture.
Use `?` for an optional symbol, `*` for zero or more, and
`items:item%Comma` for one or more items separated by commas. An alternatives
array can define several kinds of node for a recursive rule. Each must
have a distinct starting token or be distinguishable by the generator's
lookahead.

Parsie infers field types and creates `src/parser/ast.pooka` and
`src/parser/parser.pooka`. With a named module in `.lexie/lexie.toml`,
regenerate Lexie and run Parsie. The generated parser exposes
`parse_source(text)` and `parse_lexemes(lexemes)`. For a custom lexer, call
`parse_with(tokens, to_token)` and return an `ast.Token` with its kind,
text, and optional byte span, or pass normalized tokens to `parse`.

The first rule is the entry point. Set `start` to choose another.
Use `module` to change the parser path or `lexer` to select a different
Lexie module explicitly. The explicit grammar API below remains available
for existing grammars and operations that need custom actions.

## Grammar language

Parsie accepts named rules, token sequences, `|` alternatives, parenthesized
groups, and lower-case rule references. Upper-case symbols are token kinds.
Parsie dispatches on the next token kind after resolving nullable references.
Alternatives with a shared explicit first token can also dispatch on distinct
second token kinds. For a longer shared prefix, factor it into a sequence with
a grouped choice. Recursion must consume a token before returning to the same rule. Parsie computes nullable and FIRST sets to a fixed point, so those checks
stay quick even for a large grammar.

For operator precedence, give each level a rule, then fold its operator tail.
For example, the operands in a sum can be products, and the operands in a
product can be parenthesized expressions or literals.

There is no `?`, `*`, or `+` syntax. Optional productions are expressed with an
epsilon rule, and repetition stays right recursive:

```toml
[rules]
empty = ""                              # The empty production.
initializer = "Equal expression | empty"
arguments = "expression argument_tail | empty"
argument_tail = "Comma expression argument_tail | empty"
```

Without `[build]`, Parsie emits its original recogniser: the parser consumes
the entire input and returns the matched tokens in source order. Supply one
adapter function for the token kind and one for its optional half-open byte
span. With Lexie, remove its terminal `End` token before passing the located
lexemes to the parser. A custom lexer can use the same adapter with its own
token type. The generated module has no runtime dependency on Parsie or Lexie.

## Building values

A `[build]` table switches the generator to value-producing mode. Each rule
gets one action per alternative. `$0`, `$1`, … refer to the values produced by
that alternative's symbols; the action is the rule's return value. Because
different rules return different Pooka types, a building grammar also declares
`token_type`, `result_type`, and a `[returns]` type for every rule. Extra
imports and helper functions can be copied into the generated module.

```toml
module = "seam/parser"
output = "src/seam/parser.pooka"
tokens = "seam/syntax/token"
start = "program"
token_type = "token.Lexeme"
result_type = "ast.Program"

imports = ["pooka/list", "seam/ast"]
helpers = [
  '_fold_binary(left, tail) -> list.fold(tail, left, fn(current, pair) { ast.Binary(current, pair.0, pair.1) })'
]

[rules]
program = "imports declarations End"
imports = "import_decl imports | empty"
empty = ""

[returns]
program = "ast.Program"
imports = "List(ast.Import)"
empty = "List(token.Lexeme)"

[build]
program = "ast.Program($0, $1)"
imports = ["[$0, ..$1]", "[]"]
empty = "[]"
```

Consumed values that an action does not reference are bound with a leading
underscore. The generated parser therefore produces no unused-local-binding
warnings in `pooka check` or in the language server.

The generated parser has this contract:

```pooka
parse(
  tokens: List(token.Lexeme),
  kind: fn(token.Lexeme) -> String,
  span: fn(token.Lexeme) -> Option(#(Int, Int))
) -> Result(ast.Program, ParseError)
```

`ParseError(expected, found, span)` names the expected token kinds, the found
kind (`None` at end of input), and the offending token's byte span. The parser
must consume the entire stream; trailing tokens are an error.

The generated file is emitted in Parsie's canonical layout. Running
`pooka format` on it makes `generate --check` report it as stale, so format
only hand-written sources.

From this checkout, run the generated-source integration test with
`python3 scripts/check-generated.py ../../Pooka-personal/lexie`.

## Licence

Licensed under the [Apache License, Version 2.0](LICENSE).

### Use an existing AST shape

Typed rule descriptors put the return type and alternatives on the same
entry. Use these when an existing AST has shared base types or a custom
lexer supplies a language-specific token. They support the same capture
syntax, including `value?`, `value*`, `value%Comma` for one or more items,
and `value%Comma*` for zero or more.

```toml
module = "language/parser/parser"
token_type = "ast.Item"

[ast]
Item = { fields = ["kind: String"] }
Number = { fields = ["value: Item"] }

[rules]
numbers = { returns = "List(ast.Number)", branches = ["items:number%Comma* -> items"] }
number = { returns = "ast.Number", branches = ["value:IntLiteral -> Number"] }
```

For language-specific transformations, set `actions_module` to a Pooka
module. Parsie imports it as `actions`, so a rule can call a named function
without copying its implementation into the configuration. For example,
`{ returns = "ast.Expr", match = "term suffixes", build = "actions.fold($0, $1)" }`
passes the two parsed values to a function in that module.

### Generate AST nodes

An optional `[ast]` table generates a sibling `ast.pooka`. A value-producing
parser imports that module automatically. Fields are positional and follow
the array order. Use `extends` to name a base node.

```toml
[ast]
Expr = {}
Number = { extends = "Expr", fields = ["value: Int"] }
Pair = { extends = "Expr", fields = ["left: Expr", "right: Expr"] }
```

A build action can construct a node with `ast.Number(...)`. Use the usual
`[returns]` and `[build]` tables to describe rule results and how tokens
become nodes. `generate --check` also checks the generated AST.
