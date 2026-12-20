<p align="center">
  <img src="assets/parsie.png" alt="Parsie reading a book of syntax trees above the letter tiles of her name" width="280" />
</p>

# parsie

[![Package Version](https://img.shields.io/hexpm/v/parsie?style=for-the-badge&color=75618E)](https://hex.pm/packages/parsie)
[![Hex Docs](https://img.shields.io/website?url=https%3A%2F%2Fparsie.hexdocs.pm%2F&style=for-the-badge&label=hex&up_message=docs&up_color=FF891F&down_message=not%20found&down_color=lightgrey)](https://parsie.hexdocs.pm/)
[![Tests](https://img.shields.io/github/actions/workflow/status/peregrinefinch/parsie/test.yml?style=for-the-badge&label=tests)](https://github.com/peregrinefinch/parsie/actions/workflows/test.yml)

Generate Pooka parsers and syntax trees from TOML. Parsie reads the tokens [Lexie](https://hex.pm/packages/lexie) makes, so the two together take a language from text to a tree.

## Installation

```sh
pooka add parsie --dev
```

## Usage

```sh
pooka add lexie --dev
pooka add poke --dev
pooka run -m lexie init
pooka run -m parsie init
```

`init` creates an ignored `.parsie/parsie.toml`. Put your grammar there:

```toml
[rules]
sum = "first:IntLiteral rest:term* -> Sum"
term = ["Plus value:IntLiteral -> Add", "Minus value:IntLiteral -> Subtract"]
```

Run `pooka run -m lexie` and then `pooka run -m parsie`. Parsie writes `src/parser/ast.pooka` and `src/parser/parser.pooka`, which need only the standard library and Lexie's generated modules. Put this in `test/parser.spec.pooka`:

```pooka
module parser_test

import parser/ast
import parser/parser

test "reads a sum" {
  let assert Ok(ast.Sum(first, [ast.Add(two), ast.Subtract(three)])) =
    parser.parse_source("1 + 2 - 3")
  assert first.text == "1"
  assert two.text == "2"
  assert three.text == "3"
}
```

See the [guide](https://parsie.hexdocs.pm/guide.html) for the grammar, and the [API documentation](https://parsie.hexdocs.pm/) for the rest.

## Licence

Licensed under the [Apache License, Version 2.0](LICENSE).
