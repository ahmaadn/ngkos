---
name: "ngkos-cli-conventions"
description: "Project conventions for the ngkos Python CLI/TUI (Textual, Typer, SQLite, uv): folder layout, naming, Google docstrings, widget reuse and style scoping. Use for any code change in apps/cli."
---

# ngkos CLI conventions

ngkos is a daily income and expense tracker for boarding-house residents. The CLI and TUI live in `apps/cli` inside a monorepo (later joined by a React web app and a Go API). These rules keep the Python side explicit, small and easy to refactor. Follow them for new code, and move old code toward them when you touch it.

## Core principles

1. **Explicit over clever.** A reader should understand a line without opening another file. Spell names out, annotate every signature, avoid implicit magic.
2. **Less boilerplate.** Do not write code that only exists to look architectural. No getters or setters, no wrapper classes around one function, no abstract base class with a single implementation, no re-export-everything `__init__.py`. Reach for `dataclass`, `StrEnum`, `pathlib` and f-strings first.
3. **English everywhere in the code.** Identifiers, comments, docstrings, commit messages and error messages for developers are English. User-facing UI text keeps whatever language the app already uses and lives in one place (`tui/messages.py` or `cli/messages.py`), never scattered through widgets.
4. **Reuse before you build** (see Widgets below).

## Project layout

```
ngkos/
├── apps/cli/
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── src/ngkos_cli/
│   │   ├── __init__.py          # version only
│   │   ├── __main__.py          # python -m ngkos_cli
│   │   ├── config.py            # paths, env, defaults
│   │   ├── exceptions.py        # NgkosError and subclasses
│   │   ├── domain/              # pure data and rules, no I/O
│   │   │   └── models.py
│   │   ├── storage/
│   │   │   ├── base.py          # Protocol, only when a 2nd backend is real
│   │   │   ├── schema.py        # Protocol, only when a 2nd backend is real
│   │   │   └── sqlite/          # local storage; add a new folder for other backends (e.g. mysql/)
│   │   │       └── <table_name>.py  # DDL, queries, and migrations
│   │   ├── services/            # use cases, one module per area
│   │   │   ├── <service_name>.py
│   │   │   ├── transactions.py  # example
│   │   │   └── export.py        # example
│   │   ├── cli/                 # Typer entry point
│   │   │   ├── main.py
│   │   │   ├── parser.py        # "15rb", "yesterday" -> typed values
│   │   │   └── render.py        # Rich tables for terminal output
│   │   ├── tui/                 # Textual
│   │   │   ├── app.py
│   │   │   ├── themes.py        # global theme tokens
│   │   │   ├── messages.py      # user-facing strings
│   │   │   ├── screens/         # one file per screen
│   │   │   └── widgets/         # reusable widgets, one concept per file; use lazy imports
│   │   └── utils/
│   │       ├── dates.py
│   │       └── formatting.py
│   ├── tests/                   # mirrors src/ (unit/, integration/, conftest.py)
│   └── tools/build.py           # Nuitka build, accepts CLI args
├── justfile                     # Windows
└── Makefile                     # Linux/macOS
```

### Import direction

```
cli/  tui/   ->   services/   ->   storage/   ->   domain/
```

- `domain/` imports nothing from the package.
- `cli/` and `tui/` never touch `storage/` directly; they call services. This is what lets a future `storage/api/` (talking to the Go backend) replace SQLite without changing any UI code.
- `utils/` may be imported by anyone and imports nothing from the other layers.

Put new code in the lowest layer that can hold it. Parsing user text is `cli/parser.py`, not `domain/`, because it exists only for input handling. A rule about what a valid `Transaction` is belongs in `domain/`.

Use plain module names without a leading underscore. The folder already says what is internal. Keep `__init__.py` empty except for `__version__`; import from the full module path (`from ngkos_cli.services.transactions import TransactionService`) so every import tells you where the code lives.

## Naming

Names carry the explanation, so they are long enough to need no comment.

| Kind | Rule | Good | Avoid |
|---|---|---|---|
| Variable | `snake_case`, full words, unit or type when ambiguous | `expense_total_rupiah`, `start_date` | `amt`, `tmp`, `d`, `res` |
| Boolean | `is_`, `has_`, `can_`, `should_` prefix | `is_income`, `has_category` | `flag`, `income` |
| Function | `snake_case` verb phrase saying what it does | `parse_amount_text`, `list_transactions_between` | `handle`, `process`, `do_stuff` |
| Class | `PascalCase` noun | `Transaction`, `TransactionService`, `AmountInput` | `Manager`, `Helper`, `Utils` |
| Constant | `UPPER_SNAKE_CASE` at module top | `DEFAULT_CURRENCY_SYMBOL` | magic literals inline |
| Private | single leading `_` for module or class internals only | `_build_query` | double underscore |
| Exception | `...Error`, subclass of `NgkosError` | `InvalidAmountError` | bare `Exception` |
| Test | `test_<unit>_<behavior>` | `test_parse_amount_text_accepts_rb_suffix` | `test1` |

Specific patterns:

- Repository methods use storage verbs (`add`, `get`, `list_between`, `delete`); service methods use use-case verbs (`record_expense`, `summarize_month`).
- Textual handlers keep Textual's names: `on_<event>`, `action_<name>`, `watch_<reactive>`, `compose`. Custom messages are nested classes named after the past-tense event (`class Submitted(Message)`).
- Abbreviate only what everyone knows (`id`, `url`, `db`, `tui`, `cli`).

## Code style

- Python 3.12+. Annotate every parameter and return value, use `X | None` and built-in generics (`list[str]`), and start modules with `from __future__ import annotations` only if a forward reference needs it.
- Value objects are `@dataclass(frozen=True, slots=True)`. Fixed choices are `StrEnum`. Do not hand-write `__init__`, `__repr__` or `__eq__`.
- Prefer functions over classes. Create a class only when it holds state or a dependency (a service holding a repository, a widget).
- Inject dependencies through the constructor (`TransactionService(repository)`). No module-level singletons or hidden globals, because tests and the future API backend need to swap them.
- Raise a specific `NgkosError` subclass; catch it once at the UI boundary (Typer command or Textual screen) and turn it into a message. Never `except Exception: pass`.
- Keep functions short and single-purpose. If you need a comment to explain a block, extract a function whose name says the same thing.
- Format and lint with `ruff` (line length 100), type-check with `pyright`. Run through the task runner: `just lint` / `make lint`.

### Docstrings (Google style)

Write docstrings for every public module, class and function. Skip them for trivial private helpers and for test functions. Do not repeat types in the docstring because the annotations already hold them. State behavior, units, and anything non-obvious.

```python
def list_transactions_between(
    self, start_date: date, end_date: date, category: Category | None = None
) -> list[Transaction]:
    """Return transactions whose date falls in a closed interval.

    Args:
        start_date: First day to include.
        end_date: Last day to include.
        category: When given, keep only transactions of this category.

    Returns:
        Transactions ordered by date, oldest first. Empty if none match.

    Raises:
        InvalidDateRangeError: If ``end_date`` is before ``start_date``.
    """
```

Classes document public attributes in an `Attributes:` section; Textual widgets also document emitted messages and bindings. The first line is one imperative sentence ending in a period.

## Widgets (Textual)

Decide in this order and stop at the first option that fits:

1. **Reuse.** Use an existing widget from `tui/widgets/` (or a Textual built-in) and configure it through its constructor arguments, classes or reactive attributes. If a widget almost fits, add a parameter to it when the parameter is generally useful.
2. **Override.** Subclass the reusable widget and override the small part that differs: a class attribute, `DEFAULT_CSS`, `BINDINGS`, or one hook method. Keep the subclass tiny.
3. **Create new.** Write a new widget only when overriding would need more than about three overrides, would fight the parent's behavior, or the widget is genuinely specific to one screen's domain. Then build it from existing widgets via `compose` where possible.

Why this order: each new widget is code to test, style and keep in sync with the others. Reuse keeps the UI visually consistent and the codebase small.

```python
# 2. Override: only the focus color differs.
class ExpenseAmountInput(AmountInput):
    """Amount input that highlights in the error color while focused."""

    DEFAULT_CSS = """
    ExpenseAmountInput:focus { border: tall $error; }
    """
```

Widget files hold one concept each (`widgets/amount_input.py`, `widgets/transaction_table.py`). Use lazy imports for widgets so CLI and TUI startup stay fast. A widget talks to the rest of the app by posting messages upward and receiving attributes or method calls downward. It never imports a screen and never calls a service. Screens fetch data from services and hand it to widgets.

## Styling scope

Put each style in the narrowest scope that works, and move it outward only when it truly is shared:

1. **Widget** (`DEFAULT_CSS` on the widget class). Default home for anything that describes how that widget looks. It travels with the widget wherever it is reused.
2. **Screen** (`CSS` on the `Screen` class). For layout of that screen and for tweaks to a widget that apply only there (grid placement, spacing between widgets, a one-off width).
3. **Global** (`tui/themes.py` and app-level CSS). Only for theme tokens such as colors and cross-cutting rules (base background, scrollbar look). Everything else refers to tokens like `$primary`, `$error`, `$surface` instead of hard-coded hex colors.

Keep CSS inline as `DEFAULT_CSS` / `CSS` strings rather than separate `.tcss` files. It keeps style next to the code it styles, and the Nuitka build then needs no extra `--include-data-files` entries. If a `.tcss` file is ever introduced, add it to `tools/build.py` and test the built executable.

Because app-level CSS outranks `DEFAULT_CSS` in Textual, a global rule silently overrides widget styles. That is another reason to keep global CSS small.

## Tests

- `pytest`, files mirror the source tree, one behavior per test, names as in the naming table.
- Repository tests use SQLite `:memory:` through a fixture in `conftest.py`. Service tests use the real repository on `:memory:` unless the test is about error handling, then a small fake that satisfies the `Protocol`.
- TUI tests use Textual's `App.run_test()` pilot. Test widgets in isolation with a tiny host app.
- Parsers and formatters are pure functions, so cover them with parametrized tests, including bad input.

## Adding a feature (checklist)

1. Model the data in `domain/models.py`.
2. Add storage methods (and schema change) in `storage/`.
3. Add the use case in `services/` with a Google docstring.
4. Expose it: Typer command in `cli/main.py` and/or a screen in `tui/screens/`, choosing widgets by the reuse -> override -> new order.
5. Add tests per layer, then run `just lint` and `just test` (or `make` equivalents).
6. If the build is affected (new data file, dynamic import), update `tools/build.py` and run `just build-cli`.

## Tooling reminders

- Run everything through `uv` (`uv run ...`, `uv add ...`). Do not call `pip` directly.
- Windows uses the `justfile`, Linux/macOS the `Makefile`. Keep both recipes in sync when adding a task. Arguments pass through (`just build-cli --onefile`, `make build-cli ARGS="--onefile"`).
- Keep dependencies low: Typer, Textual (brings Rich) and the standard library cover most needs. Justify any new package before adding it.
