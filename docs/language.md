# Language guide for R102

This is a practical reference for the preview. The grammar and diagnostics are still evolving. Each linked example is a complete program.

## Modules and declarations

Start with `module Name contains`. Indent imports, blueprints and routines inside it. Use `import sumInts from StdIntegerMath` to bring an exported name into scope. A module may explicitly export a routine, as in the [calculation provider](../compiler/examples/r101/limit.idiom). A standalone program defines `routine main of type action implements`.

## Values and expressions

| Intent | Syntax |
| --- | --- |
| Declare a value | `create price of type integer set to 12` |
| Declare a mutable value | `create mutable count of type integer set to 0` |
| Reassign | `set count to count plus 1` |
| Build a typed collection | `create mutable prices of type list of integer set to empty list of integer` |
| Add an item | `append price into prices` |
| Call a calculation | `show sumInts taking prices` |
| Call an action | `perform display taking price` |
| Return a value | `give back price times 2` |

Declare types on bindings, parameters, loop variables and calculation results. Use `integer`, `boolean`, `string` and compound types such as `list of integer`. The operator words include `plus`, `minus`, `times`, `is`, `is not`, `at least` and `less than`. Use `and` between arguments.

## Decisions and iteration

See [orders](../examples/orders.idiom) for an inclusive comparison. Write `if condition then` followed by an indented block. Use `otherwise` alone for the alternative. A counted loop uses `for number of type integer from 1 to 5 loop`. Collections support `for every entry of type integer in prices loop`. For condition-driven iteration use `while condition loop`.

## Structured values and generics

A blueprint names properties. Read a property with `payload from node`. [Tree editing](../compiler/examples/r102/tree.idiom) uses `Tree of string`, a generic call with an explicit type argument, and `match selected with` to distinguish a present tree from an absent result. A missing path returns an absent value.

## Recovery and resources

Use `attempt` followed by an indented protected body and `recover taking failure of type AsyncFailure then` for its typed handler. [File recovery](../compiler/examples/r101/recovery.idiom) demonstrates acquisition, explicit moves into a record and a nested handler. A moved owner cannot be reused as if it still held the resource. Resource and asynchronous programs have additional restrictions described in the [implementation profile](../compiler/docs/R102_PROFILE.md).

## Tasks and channels

Use `join task worker`, `cancel task worker` and `receive from messages` as statements. A receive used for its value requires an explicitly typed binding. In the [async example](../compiler/examples/r102/select.idiom), `create result of type integer set to receive from any of inbox and other` selects one ready input. Discard a single selected value with `receive from any of inbox and other`. This local form raises an issue if nothing is ready. A readiness notification alone consumes no value.

## Diagnostics

Run `build/bin/idiom check FILE.idiom` first. A structured diagnostic such as `IDIOM-S1|E5-ASYNC001|11|13` identifies a code, line and column. Inspect the enclosing statement as well as the indicated token. For current syntax use `perform`, typed declarations and bare `otherwise`. Historical negative test files deliberately contain invalid forms.
