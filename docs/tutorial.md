# First steps

Build once with `scripts/build --verify`. Run commands from the checkout root. Files use the `.idiom` extension. Use four spaces for each level in these examples.

## 1. Print a greeting

Open [hello.idiom](../examples/hello.idiom). A module groups declarations. Execution begins in the action named `main`.

```text
module Hello contains
    routine main of type action implements
        show "Hello, IDIOM!"
```

```sh
build/bin/idiom check examples/hello.idiom
build/bin/idiom run examples/hello.idiom
```

The second command prints `Hello, IDIOM!`. Change the message and run it again.

## 2. Accumulate values

Run `build/bin/idiom run examples/total.idiom`. In [total.idiom](../examples/total.idiom), `mutable` allows reassignment and `of type integer` declares the type. Change the upper bound from 5 to 10. The sum changes from 15 to 55. Try removing the explicit type from the accumulator and running `check` to see a diagnostic.

## 3. Apply a delivery rule

[orders.idiom](../examples/orders.idiom) separates the delivery rule from the entry point. The calls pass 49 and 50 to test the threshold itself.

```sh
build/bin/idiom build examples/orders.idiom -o build/orders
./build/orders
```

Expected output

```text
Standard delivery
Free delivery
```

## 4. Add invoice amounts

[sum.idiom](../examples/sum.idiom) imports `sumInts` from `StdIntegerMath`. Run `build/bin/idiom run examples/sum.idiom` to sum 12 and 30. Append a third price of 8 before the final `show`. The result should be 50.

Continue with the [language guide](language.md) or the [standard library](stdlib.md).
