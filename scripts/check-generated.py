#!/usr/bin/env python3
"""Build the generated parser in a clean consumer with two lexer adapters."""
# SPDX-License-Identifier: Apache-2.0
import subprocess
import sys
import tempfile
from pathlib import Path

parsie = Path(__file__).resolve().parents[1]
# Lexie comes from Hex unless a checkout is given.
lexie = f'{{ path = "{Path(sys.argv[1]).resolve()}" }}' if len(sys.argv) > 1 else '">= 1.3.0 and < 2.0.0"'
with tempfile.TemporaryDirectory(prefix="parsie-integration-") as directory:
    root = Path(directory)

    def run(*args, check=True):
        return subprocess.run(["pooka", *args], cwd=root, check=check,
                              text=True, capture_output=True)

    def write(path, text):
        destination = root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text)

    write("pooka.toml", f'''
name = "parsie_example"
version = "1.0.0"

[dependencies]
pooka_stdlib = ">= 0.4.1 and < 1.0.0"

[dev-dependencies]
parsie = {{ path = "{parsie}" }}
lexie = {lexie}
''')
    write(".lexie/lexie.toml", '''
location-info = true
[module]
name = "sample/scanner"
[numbers.int]
separator = "_"
[operators]
items = ["+", "-"]
''')
    manifest = (root / "pooka.toml").read_text()
    write(".gitignore", "/build/")
    result = run("run", "-m", "parsie", "init", check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (root / "pooka.toml").read_text() == manifest
    assert (root / ".gitignore").read_text().splitlines() == ["/build/", "/.parsie/"]
    assert run("run", "-m", "parsie", "init", check=False).returncode == 1
    assert run("run", "-m", "parsie", "init", "--config", "pooka.toml", check=False).returncode == 1
    write(".parsie/parsie.toml", '''module = "sample/parser"
output = "src/sample/parser.pooka"
tokens = "sample/scanner/token"
start = "number"

[rules]
number = "IntLiteral (Plus | Minus) IntLiteral | Word" # A sum such as 42+2, or one word.
''')
    for command in [("-m", "lexie"), ("-m", "parsie", "check"),
                    ("-m", "parsie"),
                    ("-m", "parsie", "generate", "--check")]:
        result = run("run", *command, check=False)
        assert result.returncode == 0, result.stdout + result.stderr
    write("alternate/parsie.toml", (root / ".parsie/parsie.toml").read_text())
    result = run("run", "-m", "parsie", "--config", "alternate/parsie.toml", "check", check=False)
    assert result.returncode == 0 and "Checked alternate/parsie.toml" in result.stdout, result.stdout + result.stderr
    parser = root / "src/sample/parser.pooka"
    result = run("run", "-m", "parsie", "clean", check=False)
    assert result.returncode == 0 and not parser.exists(), result.stdout + result.stderr
    assert not (root / "spec.md").exists()
    assert run("run", "-m", "parsie", check=False).returncode == 0
    assert not (root / "spec.md").exists()
    original = parser.read_text()
    parser.write_text(original + "\n")
    assert run("run", "-m", "parsie", "generate", "--check", check=False).returncode == 1
    parser.write_text("// A hand-written parser.\n")
    assert run("run", "-m", "parsie", "generate", check=False).returncode == 1
    assert run("run", "-m", "parsie", "clean", check=False).returncode == 1
    assert parser.read_text() == "// A hand-written parser.\n"
    parser.write_text(original)
    write("test/adapters.spec.pooka", '''
module adapters_test

import pooka/list
import sample/parser
import sample/scanner/lexer
import sample/scanner/token

class Item(kind: String, value: Int, start: Int, end: Int)

test "a custom lexer keeps payloads and error spans" {
  let kind = fn(item: Item) { item.kind }
  let span = fn(item: Item) { Some(#(item.start, item.end)) }
  let number = Item("IntLiteral", 42, 0, 2)
  let plus = Item("Plus", 0, 2, 3)
  let minus = Item("Minus", 0, 2, 3)
  let right = Item("IntLiteral", 2, 3, 4)
  let word = Item("Word", 0, 0, 4)
  let invalid = Item("Other", 0, 3, 6)
  assert parser.parse([number, plus, right], kind, span) == Ok([number, plus, right])
  assert parser.parse([number, minus, right], kind, span) == Ok([number, minus, right])
  assert parser.parse([word], kind, span) == Ok([word])
  assert parser.parse([invalid], kind, span) == Error(parser.ParseError("IntLiteral or Word", Some("Other"), Some(#(3, 6))))
  assert parser.parse([number, invalid], kind, span) == Error(parser.ParseError("Plus or Minus", Some("Other"), Some(#(3, 6))))
  assert parser.parse([number], kind, span) == Error(parser.ParseError("Plus or Minus", None, None))
  assert parser.parse([word, invalid], kind, span) == Error(parser.ParseError("end of input", Some("Other"), Some(#(3, 6))))
  assert parser.parse([], kind, span) == Error(parser.ParseError("IntLiteral or Word", None, None))
}

test "Lexie lexemes retain their original payload and byte spans" {
  let input = lexer.lex_with_locations("42+2")
    |> list.filter(fn(item) {
      match item.token {
        token.End() -> False
        _ -> True
      }
    })
  let kind = fn(item: token.Lexeme) {
    match item.token {
      token.IntLiteral(_) -> "IntLiteral"
      token.Plus() -> "Plus"
      token.Minus() -> "Minus"
      _ -> "Unexpected"
    }
  }
  let span = fn(item: token.Lexeme) { Some(#(item.span.start.byte_offset, item.span.end.byte_offset)) }
  let assert Ok([parsed, operator, right]) = parser.parse(input, kind, span)
  assert parsed.token == token.IntLiteral("42")
  assert span(parsed) == Some(#(0, 2))
  assert operator.token == token.Plus()
  assert right.token == token.IntLiteral("2")
}
''')
    production = run("build", "--target", "prod", check=False)
    assert production.returncode == 0, production.stdout + production.stderr
    compiled = {(line.strip()) for line in (production.stdout + production.stderr).splitlines()}
    assert not {"Compiling parsie", "Compiling lexie"} & compiled, compiled
    result = run("test", check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    print(result.stdout)

    write(".parsie/parsie.toml", '''[rules]
input = "first:IntLiteral rest:value* -> Input | LeftSquare values:IntLiteral%Comma RightSquare -> ListInput"
value = ["Plus number:IntLiteral -> Add", "Minus number:IntLiteral -> Subtract"]
''')
    write(".lexie/lexie.toml", (root / ".lexie/lexie.toml").read_text().replace("location-info = true", "location-info = false") +
          '\n[punctuation]\nitems = ["[", "]", ","]\n')
    for command in [("-m", "lexie"), ("-m", "parsie"), ("-m", "parsie", "generate", "--check")]:
        result = run("run", *command, check=False)
        assert result.returncode == 0, result.stdout + result.stderr
    write("test/compact.spec.pooka", '''
module compact_test

import parser/ast
import parser/parser

test "parses Lexie source with automatic node and token types" {
  let assert Ok(ast.Input(first, rest)) = parser.parse_source("42+2-8")
  assert first == ast.Token("IntLiteral", "42", Some(#(0, 2)))
  let assert [ast.Add(added), ast.Subtract(subtracted)] = rest
  assert added.text == "2"
  assert subtracted.text == "8"
  let assert Ok(ast.Input(_, [])) = parser.parse_source("42")
  let assert Ok(ast.ListInput([one, two])) = parser.parse_source("[1,2]")
  assert one.text == "1"
  assert two.text == "2"
  let assert Error(_) = parser.parse_source("[1,]")
  let assert Error(problem) = parser.parse_source("42+?")
  assert problem.span == Some(#(3, 4))
}
''')
    result = run("test", "--compact", check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    print(result.stdout)
