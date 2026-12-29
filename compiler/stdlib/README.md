# IDIOM standard library — E4C / E5 preview

Eight IDIOM source modules. The first four are documented in `../docs/E4A_E5A_LANGUAGE.md`; three additional modules and opt-in `IDIOM_STDLIB_DIR` source lookup in `../docs/E5B_LANGUAGE.md`. `StdCheckedFiles` exports `readTextChecked` and `writeTextChecked`, which raise the built-in `FileReadFailure` or `FileWriteFailure` issues (see `../docs/E4C_LANGUAGE.md`). Local sources and vendored dependencies take precedence. No implicit global imports or network package resolver. Process and concurrency APIs remain open.

## E1–E5 consolidation

Nine source modules are shipped. Installed native compilers now discover their sibling `share/idiom/stdlib` when `IDIOM_STDLIB_DIR` is unset. Explicit nonempty overrides and local/vendored precedence remain; an empty override disables fallback. `StdJson` exports `JsonValidation`, `jsonValidate`, `JsonNode`, `JsonDocument`, `jsonParse` in addition to its previous serialization helpers. Limits and raw UTF-8 byte-span tree semantics are documented in `../docs/E1_E5_CONSOLIDATION.md`. No general JSON value conversion, generic channel or network API is implied.
`StdJson` also adds `jsonIntegers` and `jsonBooleans`; `StdPaths` adds `normalizePath` (lexical, not containment or symlink resolution).

## E2 optional continuation

Ten source modules are installed. `StdJsonQuery` returns `optional JsonNode` from `jsonNodeAt`, `jsonFirstChild`, and `jsonObjectValueRaw`. These APIs require the flat parser tree and, for raw-key matching, the original text; invalid indices and missing results return absent. Raw lookup uses exact quoted lexemes and first duplicate-key occurrence, not decoded Unicode key equality. See `../docs/E2_OPTIONAL_CONTINUATION.md`.

### StdIntTree (E2-R1)

`IntTree` is a concrete self-list recursive record (`value: integer`, `children: list of IntTree`). Import `IntTree`, `treeLeaf`, `treeBranch`, `treeChildCount`, and `treeChildAt` as needed. `treeChildAt(tree, position)` returns `optional IntTree`; use `when present of IntTree as child then` / `when absent of IntTree then`. Value semantics apply; copying a subtree is not a constant-time reference operation. Requires E2-R1 native compiler. General recursive type families are not yet supported.

### StdJsonTree (R4c)

Twelve source modules are installed. `StdJsonTree` converts validated `StdJson` parser output into recursive nominal `JsonTree` values and `JsonMember` records. Import `JsonTree`, `JsonMember`, `JsonTreeResult`, `jsonParseTree`, `jsonTreeChildAt`, and `jsonTreeObjectValueRaw` as needed. Arrays and objects preserve child order and duplicate keys; strings and numbers retain their raw lexical spelling. Navigation returns `optional JsonTree`. Existing parser limits apply. Decoded Unicode equality and numeric conversion are not provided. See `../docs/E2_RECURSIVE_R4C.md`.

### StdSafeInts (E1–E7 integration)

Thirteen source modules are installed. `StdSafeInts` exports `checkedAddInt`, `checkedSubtractInt`, `checkedMultiplyInt`, `checkedDivideInt`, `checkedRemainderInt`, `intAt`, `firstInt`, and `lastInt`. All return `optional integer`: absent on signed int64 overflow, zero divisor, INT64_MIN/-1 division or remainder, or invalid list index/empty first or last lookup. Division truncates toward zero; remainder is `a - q*b`. APIs use concrete optional representation and ordinary IDIOM source, not new symbolic ABI or resource semantics. See `../docs/E1_E7_INTEGRATION_CHECKPOINT.md`.

### E1–E5 blocker increment

`StdJsonTree` additionally exports `jsonSerializeTree` (returns `optional string`), `jsonTreeInteger` (`optional integer`), and `jsonTreeBoolean` (`optional boolean`). Serialization preserves raw number/string/key lexemes, order and duplicate keys, rejects malformed manually constructed trees, and enforces the existing JSON parser size, depth and node limits. Integer conversion is strict signed 64-bit JSON integer lexical conversion, rejecting fraction/exponent forms, invalid syntax and overflow. Boolean conversion does not coerce strings or numbers. Decoded Unicode strings, arbitrary precision numbers and generic serialization remain outside this subset.

`StdSystem.clockChecked` accepts `utc`, `epoch-seconds`, and `monotonic`. The last two return decimal text; `monotonic` uses a non-calendar monotonic timescale with nine fractional digits. Unknown selectors and clock errors raise `ClockFailure`. No local timezone or calendar arithmetic is implied.

### R15 JSON Unicode and UTC calendar APIs

`StdJson.jsonDecodeScalars(token)` accepts an entire JSON string lexeme, including quotes, and returns `optional list of integer`. The integers are Unicode scalar values (including U+0000); the API intentionally does not return a native NUL-terminated string. Valid UTF-8, all standard JSON escapes and paired surrogate escapes are decoded. Unpaired surrogates, malformed tokens and tokens over 65,536 bytes return absent. `jsonEncodeScalars(scalars)` emits a quoted ASCII JSON lexeme using lowercase Unicode escapes, returning `optional string`; invalid scalar values or output over 65,536 bytes return absent. `jsonScalarsEqual` compares scalar sequences exactly, without normalization.

`StdJsonQuery.jsonObjectValueDecoded(sourceText, nodes, parent, keyToken)` and `StdJsonTree.jsonTreeObjectValueDecoded(tree, keyToken)` compare decoded key tokens, preserve first-match semantics and skip invalid surrogate keys. The flat API requires a parser-produced node list and its original source. Existing raw-key functions are unchanged. `StdJsonTree.jsonTreeScalars` decodes string nodes only. `jsonTreeExactInteger` converts valid JSON decimal/exponent number lexemes to signed int64 if mathematically integral and representable, rejecting overflow and non-integral values without floating point. `jsonTreeInteger` remains strict integer-lexeme conversion. The existing raw parser/serializer retains its documented lexical policy; the new scalar decoder rejects unpaired surrogate escapes, not the entire raw parser.

`StdSystem` exports `UtcCalendar` (integer fields year/month/day/hour/minute/second), `utcToEpoch` (`optional integer`), `epochToUtc` (`optional UtcCalendar`), `utcLeapYear` and `utcMonthDays` (invalid year/month returns false/0 respectively). Civil time uses proleptic Gregorian years 1–9999, POSIX-style UTC seconds, no leap seconds and no local timezone. Invalid input returns absent. Existing clock selectors are unchanged. These four modules are still part of the same 13-module installed source library. R15 has ordinary native verification, not universal strict ownership admission or a new installed package qualification.

### R16 exact decimal and timezone rules

Fourteen source modules are now shipped. `StdJsonTree.jsonTreeDecimal` exposes exact `JsonDecimal` coefficient and exponent strings, and `jsonTreeBigInteger` returns exact integral decimal text up to 65,536 digits (excluding sign). Existing int64 conversions retain their contracts. `StdSystem` adds fixed-offset conversion and strict offset parsing, and `StdTimeZones` adds caller-supplied UTC transition tables with deterministic local-time gap/ambiguity classification. Automatic IANA timezone lookup and general arbitrary-precision arithmetic are not provided. See `../docs/R16_E1_E5.md` for contracts, limits and qualification boundaries.

### R37 scoped binary file prefix

`StdResourceFiles.readBytePrefix(filePath, limit)` returns `optional list of integer` containing raw bytes (0–255), stopping at EOF or the requested limit. The limit is 0–4096 inclusive. Zero still opens and closes the file. Invalid limits and checked `FileResourceFailure` return absent; the caller receives no resource ticket. The routine explicitly closes before returning present and its protected scope handles failure cleanup. It uses synchronous reads and does not guarantee cancellation, nonblocking I/O, filesystem containment, or general resource-bearing signatures. Verified under mandatory ownership admission.

### R38 checked binary output

`StdResourceFiles.writeBytes(filePath, bytes)` returns boolean. The checked native statement `write checked file at filePath containing bytes` now accepts a concrete `list of integer` in addition to its existing string payload; unchecked writes remain text-only. A binary list must contain at most 4096 integers in 0–255. Validation occurs before opening/truncating the destination. The checked primitive raises `FileWriteFailure` for validation, open, write or close errors; the wrapper maps it to false. Empty lists truncate/create an empty file. Output is synchronous whole-file replacement, not atomic or durable; an I/O failure after opening can leave partial output. The descriptor is closed exactly once even after a write failure. No stream handle, append mode or caller-owned resource signature is implied.

### R43 bounded JSON and timestamp APIs

`StdJson.jsonCompact` returns a validated compact JSON spelling without altering string/number lexemes or duplicate keys. `StdJsonQuery.jsonObjectSize`, `jsonObjectKeyIndex`, and `jsonObjectValueIndex` enumerate direct members by zero-based ordinal. `StdSystem.formatUtcOffset`, `parseRfc3339Seconds`, and `formatRfc3339Seconds` handle the whole-second uppercase fixed-offset RFC3339 subset. See `../docs/R43_IMPLEMENTATION.md` for limits and test commands. The native compiler itself remains R42.

### R46 ISO calendar date parsing

`StdSystem.parseUtcOrdinalDate("2024-060")` and `parseUtcWeekDate("2024-W09-4")` return an optional UTC calendar value at midnight (both represent 2024-02-29). They require exact `YYYY-DDD` or `YYYY-Www-D` syntax, Gregorian years 1–9999, and valid ordinal days or ISO weeks. Nonexistent week 53 and dates spilling outside the supported year range return absent. See `../docs/R46_STDLIB_REFERENCE.md` for the generated signature reference.

### R51 historical TZif offset profile

`StdTzif.tzifHistoricalOffsetSeconds(bytes, epoch)` and
`StdTzifFiles.tzifLoadHistoricalOffsetSeconds(filePath, epoch)` return optional
integer seconds east of UTC. They support standalone version-1 32-bit tables
and selected 64-bit transition blocks in version 2–4 files, including offsets
not divisible by 60. The input cap is 65,536 bytes; the file API proves EOF
and closes the resource before parsing. The queried instant must lie from the
first through the last explicit transition (inclusive), except for an
unambiguous non-DST single-type zero-transition table. The latter must have a
matching fixed footer in v2–v4. The unused compatibility table is checked for
header/length bounds; recurring footer syntax is not interpreted for historical
queries. Selected-table timestamps, indexes, offset bounds, abbreviation
termination, DST/indicator bytes and footer framing are checked. Leap-bearing
files, prehistory, post-table extrapolation and unsupported input return absent.
The existing minute-valued `TzifWindow` API does not change.

### R52 bounded leap-second correction lookup

`StdTzif.tzifLeapCorrectionAt(bytes, leapTime)` and
`StdTzifFiles.tzifLoadLeapCorrectionAt(filePath, leapTime)` return an optional
cumulative correction in seconds in the **UNIX-leap** time scale (not a POSIX
Unix timestamp and not TAI-UTC). They validate the selected leap table's
framing, monotonic occurrences, correction steps and UTC month boundaries,
including v4 truncated-start records and final expiration markers. Queries
before an unknown truncated history or at/after expiration return absent.
No-leap tables return zero. Leap data is bounded by the existing 65,536-byte
file limit and supported Gregorian range for leap events. The API does not
validate all non-leap payload fields, perform leap-aware local civil conversion,
interpret all POSIX footer rules, or claim complete RFC 9636 conformance. The
POSIX-time offset/window APIs continue to reject leap-bearing TZif files.
