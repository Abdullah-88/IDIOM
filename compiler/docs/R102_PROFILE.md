# R102 implementation profile

## Receiving from a choice of channels

Inside the async attempt profile, the new forms are

```idiom
create result of type integer set to receive from any of inbox and other
receive from any of inbox and other
```

The first form requires an explicit integer type. The second discards exactly one value. Each list contains two to 32 distinct, previously declared integer channels joined by and. The selector checks the listed queues starting at the attempt's rotating cursor, wrapping at the list length. The next selection starts after the successful list index. Empty sets of ready queues raise a recoverable issue immediately. There is no implicit blocking in the local source profile. The E5-ASYNC001 compiler diagnostic points to the statement. The editor further identifies duplicate, undeclared and malformed choices.

The native select_take102 function can block for a bounded interval or indefinitely. Workers have independent cursor, index and empty output storage. The descriptor is a readiness hint. Only take96 transfers ownership. Competing consumers retry after a lost race under the original monotonic deadline. Cancellation remains pending until the descriptor owner resets it. Cancellation observed at poll has priority. A delivery already committed is final. Closed inputs drain before EOF. Keep addresses stable through the last join. Configure capacity before sharing. Every message owns a unique payload and a nonthrowing destructor usable from a receiving thread. Arbitrary payloads and worker-shared selection currently use this runtime interface.

## Recovery and synchronization

r102_recovery in the IDIOM driver rejects mutable bindings and sparse active owner indices for buffer recovery. The adapter marshals declaration flags and live indices. Other native safety checks remain. The single-writer group102 extension journals insertions and replacements across distinct resource trees. Nested commit transfers history to its parent. Rollback replays changes in reverse execution order. Callers guarantee unique owned payloads, stable trees and non-reentrant, nonthrowing disposal. Group membership and family IDs are provided by the native caller.

choose_locks102 validates all runtime alternatives and reserves a complete set of shared and exclusive slots in a single bank critical section. Release the returned lease on the same thread. A busy bank yields EBUSY. This is a nonblocking native API. General language-level transactions and selectable lock sets remain open.

## ABI, specialization and recursive data

export-lifetime parses canonical LF declarations up to 64 KiB with up to 64 explicit parameters. Supply distinct nonzero nominal type IDs as decimal or hexadecimal. One blueprint and exported calculation may define a fixed mapping or two alternatives based on argument count. Each output must have the origin's type and each exclusive origin can appear only once per arm. The generated ILT1 wrapper calls acquire100 from extensions/lifetime100.c. This command is a separate compiler entry point. Arbitrary inferred escaping references remain outside its scope.

The companion tool tools/branch102.py compile COMPILER SOURCE ARCHIVE checks an exported integer calculation using an importing client. It serializes a comparison and two expression results. The bind command takes ARCHIVE OUTPUT followed by explicit integer arguments and specializes only the selected arm to an IDEX99 body for specialize-bound. Values and intermediate results must be in 0 through 9999. The body supports one final conditional with two returns. General loops and independent arbitrary routines remain open.

StdTreeEdit.replaceSubtree accepts an explicitly specialized tree, a zero-based index list and a replacement of the same tree type. It returns absent for a missing path. An empty path replaces the root. The recursion uses one instantiated type and stack space proportional to path depth. General polymorphic recursion remains open.

## Qualification boundaries

Use the separate evidence file for executed checks. This document describes the preview, without freezing the entire grammar or diagnostic catalog. Linux eventfd, the external native adapter, limited source profiles and remaining ownership checks are relevant to portability and Alpha readiness.

## Locked workspace tools

Run python3 tools/workspace101.py COMPILER status MANIFEST LOCKFILE to report a JSON diff of the local source and dependency closure. A clean lock exits with zero. A changed snapshot exits with one. Missing required manifests and unreadable files are errors. The verify command runs native workspace check and lint in sequence on one private snapshot after an exact lock comparison. Neither command edits the lock.

## Ownership parity test

After generating a patched compiler profile, run bash tests/r102/recovery.sh PROFILE.c to exercise the IDIOM routine against the prior recovery rule for all 16-bit masks and 64-bit boundaries under GCC and Clang. This test is separate from the installed compiler differential.
