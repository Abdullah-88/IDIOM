# R44 executable examples

Use the packaged native `idiom` executable (R42 compiler, R44 standard library).
From this directory:

```sh
idiom run --ownership-required json_array.idiom -- '1.2300' ' {"x":true} ' '"a b"'
# [1.2300,{"x":true},"a b"]
# []
idiom run --ownership-required json_object.idiom -- 'name' 'name' '"first"' '2'
# {"name":"first","name":2}
# {}
# absent
idiom run --ownership-required calendar.idiom -- '2024-02-29T00:00:00Z'
# 60
# 4
# 2024-060
idiom run --ownership-required protected_mutation.idiom
# 6 / 2 / true / changed / 2 / 4 / 5 / 7 / 3 / 5 (one value per line)
```

The JSON examples validate every raw value and the combined output. Object keys are ordinary IDIOM strings (automatically quoted); duplicate keys and member order are preserved. Invalid or oversized documents yield absent. The examples use the existing validator's 65,536-byte and 32-container-depth limits, not a general-purpose streaming serializer. Calendar operations use proleptic Gregorian UTC, no leap seconds, years 1 through 9999. Protected ordinary-value mutation is a verified fixture for already admitted storage classes; resource-bearing signatures are still fenced. These examples are not a general guarantee for every possible resource, loan, or exception interaction.
