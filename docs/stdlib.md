# Standard library reference

Import a name before declaring routines in the module. Generic calls use explicit type arguments. Follow a module link for its implementation and error paths.

```text
module Invoice contains
    import sumInts from StdIntegerMath
    routine main of type action implements
        create mutable prices of type list of integer set to empty list of integer
        append 12 into prices
        append 30 into prices
        show sumInts taking prices
```

The example prints `42`. Start with [StdText](#stdtext) for strings, [StdIntegerMath](#stdintegermath) for integer lists and [StdTreeEdit](#stdtreeedit) for persistent tree edits.

## StdBatch

[Source](../compiler/stdlib/StdBatch.idiom)

- `routine batchWidths of type calculation generic over T taking entries of type list of T and firstSize of type integer and secondSize of type integer and firstRound of type boolean giving back list of integer`

## StdBoolMap

[Source](../compiler/stdlib/StdBoolMap.idiom)

- `routine keysOfMapBool of type calculation generic over T taking entries of type list of BoolEntry of T giving back list of boolean`
- `routine valuesOfMapBool of type calculation generic over T taking entries of type list of BoolEntry of T giving back list of T`
- `routine differenceByKeyBool of type calculation generic over T taking lhs of type list of BoolEntry of T and rhs of type list of BoolEntry of T giving back list of BoolEntry of T`
- `routine unionByKeyBool of type calculation generic over T taking lhs of type list of BoolEntry of T and rhs of type list of BoolEntry of T giving back list of BoolEntry of T`
- `routine commonByKeyBool of type calculation generic over T taking lhs of type list of BoolEntry of T and rhs of type list of BoolEntry of T giving back list of BoolEntry of T`
- `routine includesKeyBool of type calculation generic over T taking entries of type list of BoolEntry of T and wanted of type boolean giving back boolean`
- `blueprint BoolEntry generic over T defines`
- `routine putValueBool of type calculation generic over T taking entries of type list of BoolEntry of T and wanted of type boolean and replacement of type T giving back list of BoolEntry of T`
- `routine lookupValueBool of type calculation generic over T taking entries of type list of BoolEntry of T and wanted of type boolean giving back optional T`
- `routine withoutKeyBool of type calculation generic over T taking entries of type list of BoolEntry of T and unwanted of type boolean giving back list of BoolEntry of T`

## StdCheckedFiles

[Source](../compiler/stdlib/StdCheckedFiles.idiom)

- `routine readTextChecked of type calculation taking pathText of type string giving back string`
- `routine writeTextChecked of type action taking pathText of type string and contentText of type string`

## StdCollections

[Source](../compiler/stdlib/StdCollections.idiom)

- `routine uniqueInts of type calculation taking values of type list of integer giving back list of integer`
- `routine unionInts of type calculation taking lhs of type list of integer and rhs of type list of integer giving back list of integer`
- `routine intersectInts of type calculation taking lhs of type list of integer and rhs of type list of integer giving back list of integer`
- `routine differenceInts of type calculation taking lhs of type list of integer and rhs of type list of integer giving back list of integer`
- `routine filterRange of type calculation taking values of type list of integer and lo of type integer and hi of type integer giving back list of integer`
- `routine indexOfInt of type calculation taking values of type list of integer and wanted of type integer giving back integer`
- `routine sortedUniqueInts of type calculation taking values of type list of integer giving back list of integer`
- `routine containsInt of type calculation taking values of type list of integer and wanted of type integer giving back boolean`
- `routine reverseInts of type calculation taking values of type list of integer giving back list of integer`

## StdCsv

[Source](../compiler/stdlib/StdCsv.idiom)

- `blueprint CsvRow defines`
- `routine parseCsv of type calculation taking sourceText of type string giving back optional list of CsvRow`
- `routine formatCsv of type calculation taking rows of type list of CsvRow giving back string`

## StdCsvFiles

[Source](../compiler/stdlib/StdCsvFiles.idiom)

- `routine readCsvChecked of type calculation taking pathText of type string giving back optional list of CsvRow`
- `routine writeCsvChecked of type action taking pathText of type string and rows of type list of CsvRow`

## StdDictionary

[Source](../compiler/stdlib/StdDictionary.idiom)

- `blueprint TextEntry defines`
- `routine putText of type calculation taking entries of type list of TextEntry and wanted of type string and newText of type string giving back list of TextEntry`
- `routine getText of type calculation taking entries of type list of TextEntry and wanted of type string giving back optional string`
- `routine removeText of type calculation taking entries of type list of TextEntry and unwanted of type string giving back list of TextEntry`
- `routine hasKey of type calculation taking entries of type list of TextEntry and wanted of type string giving back boolean`
- `routine dictionaryKeys of type calculation taking entries of type list of TextEntry giving back list of string`

## StdDurations

[Source](../compiler/stdlib/StdDurations.idiom)

- `routine secondsBetween of type calculation taking earlier of type string and later of type string giving back optional integer`
- `routine shiftUtc of type calculation taking stamp of type string and seconds of type integer giving back optional string`

## StdEquality

[Source](../compiler/stdlib/StdEquality.idiom)

- `Equatable`
- `routine positionOf of type calculation generic over T where T conforms to Equatable taking values of type list of T and wanted of type T and cursor of type integer giving back integer`
- `routine includesValue of type calculation generic over T where T conforms to Equatable taking values of type list of T and wanted of type T giving back boolean`
- `routine uniqueValues of type calculation generic over T where T conforms to Equatable taking values of type list of T giving back list of T`
- `routine sharedValues of type calculation generic over T where T conforms to Equatable taking lhs of type list of T and rhs of type list of T giving back list of T`
- `routine remainingValues of type calculation generic over T where T conforms to Equatable taking lhs of type list of T and rhs of type list of T giving back list of T`
- `routine combinedValues of type calculation generic over T where T conforms to Equatable taking lhs of type list of T and rhs of type list of T giving back list of T`

## StdFiles

[Source](../compiler/stdlib/StdFiles.idiom)

- `routine pathExists of type calculation taking pathText of type string giving back boolean`

## StdHost

[Source](../compiler/stdlib/StdHost.idiom)

- `routine environmentOr of type calculation taking keyText of type string and fallback of type string giving back string`
- `routine runProgram of type calculation taking programPath of type string and parameters of type list of string giving back integer`
- `routine directoryExists of type calculation taking pathText of type string giving back boolean`
- `routine createDirectories of type calculation taking pathText of type string giving back integer`
- `routine removeEmptyDirectory of type calculation taking pathText of type string giving back integer`

## StdIntMap

[Source](../compiler/stdlib/StdIntMap.idiom)

- `routine keysOfMapInt of type calculation generic over T taking entries of type list of IntEntry of T giving back list of integer`
- `routine valuesOfMapInt of type calculation generic over T taking entries of type list of IntEntry of T giving back list of T`
- `routine differenceByKeyInt of type calculation generic over T taking lhs of type list of IntEntry of T and rhs of type list of IntEntry of T giving back list of IntEntry of T`
- `routine unionByKeyInt of type calculation generic over T taking lhs of type list of IntEntry of T and rhs of type list of IntEntry of T giving back list of IntEntry of T`
- `routine commonByKeyInt of type calculation generic over T taking lhs of type list of IntEntry of T and rhs of type list of IntEntry of T giving back list of IntEntry of T`
- `routine includesKeyInt of type calculation generic over T taking entries of type list of IntEntry of T and wanted of type integer giving back boolean`
- `blueprint IntEntry generic over T defines`
- `routine putValueInt of type calculation generic over T taking entries of type list of IntEntry of T and wanted of type integer and replacement of type T giving back list of IntEntry of T`
- `routine lookupValueInt of type calculation generic over T taking entries of type list of IntEntry of T and wanted of type integer giving back optional T`
- `routine withoutKeyInt of type calculation generic over T taking entries of type list of IntEntry of T and unwanted of type integer giving back list of IntEntry of T`

## StdIntTree

[Source](../compiler/stdlib/StdIntTree.idiom)

- `blueprint IntTree defines`
- `routine treeLeaf of type calculation taking number of type integer giving back IntTree`
- `routine treeBranch of type calculation taking number of type integer and branches of type list of IntTree giving back IntTree`
- `routine treeChildAt of type calculation taking tree of type IntTree and position of type integer giving back optional IntTree`
- `routine treeChildCount of type calculation taking tree of type IntTree giving back integer`

## StdIntegerMath

[Source](../compiler/stdlib/StdIntegerMath.idiom)

- `routine sortedInts of type calculation taking numbers of type list of integer giving back list of integer`
- `routine floorSquareRoot of type calculation taking radicand of type integer giving back integer`
- `routine floorCubeRoot of type calculation taking radicand of type integer giving back integer`
- `routine sumInts of type calculation taking numbers of type list of integer giving back integer`
- `routine absoluteInt of type calculation taking numberValue of type integer giving back integer`

## StdJson

[Source](../compiler/stdlib/StdJson.idiom)

- `routine jsonQuote of type calculation taking inputText of type string giving back string`
- `routine jsonInteger of type calculation taking number of type integer giving back string`
- `routine jsonBoolean of type calculation taking flag of type boolean giving back string`
- `routine jsonStrings of type calculation taking values of type list of string giving back string`
- `routine jsonIntegers of type calculation taking values of type list of integer giving back string`
- `routine jsonBooleans of type calculation taking values of type list of boolean giving back string`
- `JsonValidation`
- `routine jsonValidate of type calculation taking sourceText of type string giving back JsonValidation`
- `blueprint JsonNode defines`
- `JsonDocument`
- `routine jsonParse of type calculation taking sourceText of type string giving back JsonDocument`
- `routine jsonDecodeScalars of type calculation taking token of type string giving back optional list of integer`
- `routine jsonEncodeScalars of type calculation taking scalars of type list of integer giving back optional string`
- `routine jsonScalarsEqual of type calculation taking lhs of type list of integer and rhs of type list of integer giving back boolean`
- `routine jsonCompact of type calculation taking sourceText of type string giving back optional string`
- `routine jsonArrayFromRaw of type calculation taking values of type list of string giving back optional string`
- `routine jsonObjectFromRaw of type calculation taking keys of type list of string and values of type list of string giving back optional string`
- `routine jsonAsInteger of type calculation taking sourceText of type string giving back optional integer`
- `routine jsonAsBoolean of type calculation taking sourceText of type string giving back optional boolean`
- `routine jsonObjectFromStrings of type calculation taking keys of type list of string and values of type list of string giving back optional string`

## StdJsonNumbers

[Source](../compiler/stdlib/StdJsonNumbers.idiom)

- `routine parseJsonInts of type calculation taking sourceText of type string giving back optional list of integer`

## StdJsonQuery

[Source](../compiler/stdlib/StdJsonQuery.idiom)

- `routine jsonNodeAt of type calculation taking nodes of type list of JsonNode and position of type integer giving back optional JsonNode`
- `routine jsonFirstChild of type calculation taking nodes of type list of JsonNode and parent of type integer giving back optional JsonNode`
- `routine jsonObjectValueRaw of type calculation taking sourceText of type string and nodes of type list of JsonNode and parent of type integer and rawKey of type string giving back optional JsonNode`
- `routine jsonObjectValueDecoded of type calculation taking sourceText of type string and nodes of type list of JsonNode and parent of type integer and keyToken of type string giving back optional JsonNode`
- `routine jsonArrayIndex of type calculation taking nodes of type list of JsonNode and parent of type integer and element of type integer giving back optional integer`
- `routine jsonArraySize of type calculation taking nodes of type list of JsonNode and parent of type integer giving back optional integer`
- `routine jsonNodeText of type calculation taking sourceText of type string and nodes of type list of JsonNode and position of type integer giving back optional string`
- `routine jsonObjectSize of type calculation taking nodes of type list of JsonNode and parent of type integer giving back optional integer`
- `routine jsonObjectKeyIndex of type calculation taking nodes of type list of JsonNode and parent of type integer and member of type integer giving back optional integer`
- `routine jsonObjectValueIndex of type calculation taking nodes of type list of JsonNode and parent of type integer and member of type integer giving back optional integer`

## StdJsonSerialize

[Source](../compiler/stdlib/StdJsonSerialize.idiom)

- `JsonSerializable`
- `routine serializeJson of type calculation generic over T where T conforms to JsonSerializable taking subject of type T giving back optional string`
- `routine serializeJsonList of type calculation generic over T where T conforms to JsonSerializable taking values of type list of T giving back optional string`
- `routine serializeJsonObject of type calculation generic over T where T conforms to JsonSerializable taking keys of type list of string and values of type list of T giving back optional string`

## StdJsonTree

[Source](../compiler/stdlib/StdJsonTree.idiom)

- `JsonTree`
- `blueprint JsonMember defines`
- `JsonTreeResult`
- `routine jsonParseTree of type calculation taking sourceText of type string giving back JsonTreeResult`
- `routine jsonTreeChildAt of type calculation taking tree of type JsonTree and position of type integer giving back optional JsonTree`
- `routine jsonTreeObjectValueRaw of type calculation taking tree of type JsonTree and keyText of type string giving back optional JsonTree`
- `routine jsonSerializeTree of type calculation taking tree of type JsonTree giving back optional string`
- `routine jsonTreeInteger of type calculation taking tree of type JsonTree giving back optional integer`
- `routine jsonTreeBoolean of type calculation taking tree of type JsonTree giving back optional boolean`
- `routine jsonTreeScalars of type calculation taking tree of type JsonTree giving back optional list of integer`
- `routine jsonTreeObjectValueDecoded of type calculation taking tree of type JsonTree and keyToken of type string giving back optional JsonTree`
- `routine jsonTreeExactInteger of type calculation taking tree of type JsonTree giving back optional integer`
- `blueprint JsonDecimal defines`
- `routine jsonTreeDecimal of type calculation taking tree of type JsonTree giving back optional JsonDecimal`
- `routine jsonTreeBigInteger of type calculation taking tree of type JsonTree giving back optional string`

## StdKeyed

[Source](../compiler/stdlib/StdKeyed.idiom)

- `Indexable`
- `routine putKey of type calculation generic over T taking entries of type list of KeyValue of T and wanted of type Indexable and replacement of type T giving back list of KeyValue of T`
- `routine getKey of type calculation generic over T taking entries of type list of KeyValue of T and wanted of type Indexable giving back optional T`
- `routine dropKey of type calculation generic over T taking entries of type list of KeyValue of T and wanted of type Indexable giving back list of KeyValue of T`
- `routine keyFor of type calculation generic over T where T conforms to Indexable taking value of type T giving back string`
- `routine uniqueByKey of type calculation generic over T where T conforms to Indexable taking values of type list of T giving back list of T`

## StdMap

[Source](../compiler/stdlib/StdMap.idiom)

- `routine keysOfMap of type calculation generic over T taking entries of type list of KeyValue of T giving back list of string`
- `routine valuesOfMap of type calculation generic over T taking entries of type list of KeyValue of T giving back list of T`
- `routine differenceByKey of type calculation generic over T taking lhs of type list of KeyValue of T and rhs of type list of KeyValue of T giving back list of KeyValue of T`
- `routine unionByKey of type calculation generic over T taking lhs of type list of KeyValue of T and rhs of type list of KeyValue of T giving back list of KeyValue of T`
- `routine commonByKey of type calculation generic over T taking lhs of type list of KeyValue of T and rhs of type list of KeyValue of T giving back list of KeyValue of T`
- `routine includesKey of type calculation generic over T taking entries of type list of KeyValue of T and wanted of type string giving back boolean`
- `blueprint KeyValue generic over T defines`
- `routine putValue of type calculation generic over T taking entries of type list of KeyValue of T and wanted of type string and replacement of type T giving back list of KeyValue of T`
- `routine lookupValue of type calculation generic over T taking entries of type list of KeyValue of T and wanted of type string giving back optional T`
- `routine withoutKey of type calculation generic over T taking entries of type list of KeyValue of T and unwanted of type string giving back list of KeyValue of T`

## StdMath

[Source](../compiler/stdlib/StdMath.idiom)

- `routine minInt of type calculation taking a of type integer and b of type integer giving back integer`
- `routine maxInt of type calculation taking a of type integer and b of type integer giving back integer`
- `Quotient`
- `routine tryQuotient of type calculation taking a of type integer and b of type integer giving back Quotient`

## StdMeasures

[Source](../compiler/stdlib/StdMeasures.idiom)

- `routine greatestDivisor of type calculation taking lhs of type integer and rhs of type integer giving back optional integer`
- `routine modeInt of type calculation taking values of type list of integer giving back optional integer`

## StdNumbers

[Source](../compiler/stdlib/StdNumbers.idiom)

- `IntegerParse`
- `routine parseInteger of type calculation taking inputText of type string giving back IntegerParse`

## StdPaths

[Source](../compiler/stdlib/StdPaths.idiom)

- `routine isAbsolutePath of type calculation taking pathText of type string giving back boolean`
- `routine joinPath of type calculation taking parentText of type string and childText of type string giving back string`
- `routine normalizePath of type calculation taking pathText of type string giving back string`

## StdProcesses

[Source](../compiler/stdlib/StdProcesses.idiom)

- `blueprint ProcessRequest defines`
- `blueprint ProcessResult defines`
- `routine runRequest of type calculation taking request of type ProcessRequest giving back ProcessResult`
- `routine runRequests of type calculation taking requests of type list of ProcessRequest giving back list of ProcessResult`

## StdRangeJson

[Source](../compiler/stdlib/StdRangeJson.idiom)

- `blueprint IntRange defines`
- `routine decodeRange of type calculation taking sourceText of type string giving back optional IntRange`
- `routine encodeRange of type calculation taking bounds of type IntRange giving back string`

## StdReduction

[Source](../compiler/stdlib/StdReduction.idiom)

- `routine reductionWidths of type calculation generic over T taking entries of type list of T giving back list of integer`

## StdResourceFiles

[Source](../compiler/stdlib/StdResourceFiles.idiom)

- `routine readBytePrefix of type calculation taking filePath of type string and limit of type integer giving back optional list of integer`
- `routine writeBytes of type calculation taking filePath of type string and bytes of type list of integer giving back boolean`
- `routine readCompleteBytes of type calculation taking filePath of type string and limit of type integer giving back optional list of integer`

## StdSafeInts

[Source](../compiler/stdlib/StdSafeInts.idiom)

- `routine checkedAddInt of type calculation taking lhs of type integer and rhs of type integer giving back optional integer`
- `routine checkedSubtractInt of type calculation taking lhs of type integer and rhs of type integer giving back optional integer`
- `routine checkedMultiplyInt of type calculation taking lhs of type integer and rhs of type integer giving back optional integer`
- `routine checkedPowerInt of type calculation taking baseNumber of type integer and exponentValue of type integer giving back optional integer`
- `routine checkedDivideInt of type calculation taking lhs of type integer and rhs of type integer giving back optional integer`
- `routine checkedRemainderInt of type calculation taking lhs of type integer and rhs of type integer giving back optional integer`
- `routine intAt of type calculation taking values of type list of integer and position of type integer giving back optional integer`
- `routine firstInt of type calculation taking values of type list of integer giving back optional integer`
- `routine lastInt of type calculation taking values of type list of integer giving back optional integer`

## StdSchedule

[Source](../compiler/stdlib/StdSchedule.idiom)

- `routine scheduledWidths of type calculation generic over T taking entries of type list of T and stages of type list of integer and level of type integer giving back list of integer`

## StdSeries

[Source](../compiler/stdlib/StdSeries.idiom)

- `routine readSeries of type calculation taking dataText of type string and columnName of type string giving back optional list of integer`

## StdSet

[Source](../compiler/stdlib/StdSet.idiom)

- `routine hasElement of type calculation generic over T taking values of type list of T and target of type T giving back boolean`
- `routine insertElement of type calculation generic over T taking values of type list of T and target of type T giving back list of T`
- `routine uniqueValues of type calculation generic over T taking values of type list of T giving back list of T`
- `routine setUnion of type calculation generic over T taking lhs of type list of T and rhs of type list of T giving back list of T`
- `routine setIntersection of type calculation generic over T taking lhs of type list of T and rhs of type list of T giving back list of T`
- `routine setDifference of type calculation generic over T taking lhs of type list of T and rhs of type list of T giving back list of T`

## StdStatistics

[Source](../compiler/stdlib/StdStatistics.idiom)

- `blueprint IntegerSummary defines`
- `routine summarizeInts of type calculation taking values of type list of integer giving back optional IntegerSummary`

## StdStreams

[Source](../compiler/stdlib/StdStreams.idiom)

- `routine readWindow of type calculation taking filePath of type string and offset of type integer and limit of type integer giving back optional list of integer`

## StdSystem

[Source](../compiler/stdlib/StdSystem.idiom)

- `routine runProcessChecked of type calculation taking argv of type list of string giving back integer`
- `routine getEnvironmentChecked of type calculation taking nameText of type string giving back string`
- `routine clockChecked of type calculation taking selector of type string giving back string`
- `blueprint UtcCalendar defines`
- `routine utcToEpoch of type calculation taking civil of type UtcCalendar giving back optional integer`
- `routine epochToUtc of type calculation taking epoch of type integer giving back optional UtcCalendar`
- `routine utcLeapYear of type calculation taking yearValue of type integer giving back boolean`
- `routine utcMonthDays of type calculation taking yearValue of type integer and monthValue of type integer giving back integer`
- `routine offsetToEpoch of type calculation taking civil of type UtcCalendar and offsetMinutes of type integer giving back optional integer`
- `routine epochToOffset of type calculation taking epoch of type integer and offsetMinutes of type integer giving back optional UtcCalendar`
- `routine parseUtcOffset of type calculation taking offsetText of type string giving back optional integer`
- `routine formatUtcOffset of type calculation taking offsetMinutes of type integer giving back optional string`
- `routine parseRfc3339Seconds of type calculation taking sourceText of type string giving back optional integer`
- `routine formatRfc3339Seconds of type calculation taking epoch of type integer and offsetMinutes of type integer giving back optional string`
- `routine utcOrdinalDay of type calculation taking civil of type UtcCalendar giving back optional integer`
- `routine utcIsoWeekday of type calculation taking civil of type UtcCalendar giving back optional integer`
- `routine formatUtcOrdinalDate of type calculation taking civil of type UtcCalendar giving back optional string`
- `blueprint TimestampParts defines`
- `routine parseRfc3339Fraction of type calculation taking sourceText of type string giving back optional TimestampParts`
- `routine formatRfc3339Fraction of type calculation taking stamp of type TimestampParts and offsetMinutes of type integer giving back optional string`
- `routine formatUtcWeekDate of type calculation taking civil of type UtcCalendar giving back optional string`
- `routine parseUtcOrdinalDate of type calculation taking sourceText of type string giving back optional UtcCalendar`
- `routine parseUtcWeekDate of type calculation taking sourceText of type string giving back optional UtcCalendar`

## StdTableJson

[Source](../compiler/stdlib/StdTableJson.idiom)

- `routine tableJson of type calculation taking rows of type list of CsvRow giving back optional string`

## StdText

[Source](../compiler/stdlib/StdText.idiom)

- `routine findText of type calculation taking sourceText of type string and needle of type string giving back integer`
- `routine containsText of type calculation taking sourceText of type string and needle of type string giving back boolean`
- `routine hasSuffix of type calculation taking sourceText of type string and suffix of type string giving back boolean`
- `routine trimText of type calculation taking sourceText of type string giving back string`
- `routine splitText of type calculation taking sourceText of type string and separator of type string giving back list of string`
- `routine replaceText of type calculation taking sourceText of type string and needle of type string and replacement of type string giving back string`
- `routine hasPrefix of type calculation taking valueText of type string and prefixText of type string giving back boolean`
- `routine joinText of type calculation taking parts of type list of string and separator of type string giving back string`

## StdTimeZones

[Source](../compiler/stdlib/StdTimeZones.idiom)

- `blueprint ZoneTransition defines`
- `blueprint ZoneRules defines`
- `blueprint ZonedCivil defines`
- `LocalTimeResult`
- `routine zoneValidate of type calculation taking rules of type ZoneRules giving back boolean`
- `routine zoneOffsetAt of type calculation taking rules of type ZoneRules and epoch of type integer giving back optional integer`
- `routine zoneToLocal of type calculation taking rules of type ZoneRules and epoch of type integer giving back optional ZonedCivil`
- `routine zoneResolveLocal of type calculation taking rules of type ZoneRules and civil of type UtcCalendar giving back LocalTimeResult`

## StdTree

[Source](../compiler/stdlib/StdTree.idiom)

- `blueprint Tree generic over T defines`
- `routine leafNode of type calculation generic over T taking value of type T giving back Tree of T`
- `routine branchNode of type calculation generic over T taking value of type T and branches of type list of Tree of T giving back Tree of T`
- `routine nodeCount of type calculation generic over T taking root of type Tree of T giving back integer`
- `routine nodeAtPath of type calculation generic over T taking root of type Tree of T and indices of type list of integer giving back optional Tree of T`
- `routine treeHeight of type calculation generic over T taking root of type Tree of T giving back integer`
- `routine withChild of type calculation generic over T taking root of type Tree of T and child of type Tree of T giving back Tree of T`

## StdTreeEdit

[Source](../compiler/stdlib/StdTreeEdit.idiom)

- `routine replaceSubtree of type calculation generic over T taking root of type Tree of T and indices of type list of integer and replacement of type Tree of T giving back optional Tree of T`

## StdTreeIndex

[Source](../compiler/stdlib/StdTreeIndex.idiom)

- `routine subtreeSizes of type calculation generic over T taking root of type Tree of T giving back Tree of integer`
- `routine truncateTree of type calculation generic over T taking root of type Tree of T and depth of type integer giving back Tree of T`

## StdTzif

[Source](../compiler/stdlib/StdTzif.idiom)

- `blueprint TzifWindow defines`
- `routine tzifParseWindow of type calculation taking bytes of type list of integer and lowerEpoch of type integer and upperEpoch of type integer giving back optional TzifWindow`
- `routine tzifOffsetAt of type calculation taking window of type TzifWindow and epoch of type integer giving back optional integer`
- `routine tzifHistoricalOffsetSeconds of type calculation taking bytes of type list of integer and epoch of type integer giving back optional integer`
- `routine tzifLeapCorrectionAt of type calculation taking bytes of type list of integer and leapTime of type integer giving back optional integer`
- `routine tzifLeapToUtc of type calculation taking bytes of type list of integer and leapTime of type integer giving back optional UtcCalendar`
- `routine tzifToLocal of type calculation taking window of type TzifWindow and epoch of type integer giving back optional ZonedCivil`
- `routine tzifResolveLocal of type calculation taking window of type TzifWindow and civil of type UtcCalendar giving back LocalTimeResult`

## StdTzifFiles

[Source](../compiler/stdlib/StdTzifFiles.idiom)

- `routine tzifLoadLeapCorrectionAt of type calculation taking filePath of type string and leapTime of type integer giving back optional integer`
- `routine tzifLoadLeapToUtc of type calculation taking filePath of type string and leapTime of type integer giving back optional UtcCalendar`
- `routine tzifLoadHistoricalOffsetSeconds of type calculation taking filePath of type string and epoch of type integer giving back optional integer`
- `routine tzifLoadWindow of type calculation taking filePath of type string and lowerEpoch of type integer and upperEpoch of type integer giving back optional TzifWindow`

