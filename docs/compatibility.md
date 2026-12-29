# Compatibility and limitations

R102 is a development preview. Expect source and binary changes. Keep compiler, adapter, runtime headers and module contracts at the same revision.

| Area | Current scope |
| --- | --- |
| Host | Linux x86-64, GCC or Clang, GNU userland and pthreads. The asynchronous runtime uses Linux eventfd. Other operating systems and architectures are unqualified. |
| Language | Explicit types are required. Grammar and diagnostic locations can still change. Older fixtures may exercise rejected syntax. |
| Ownership | Some safety decisions still reside in the native adapter. Mixed-family rollback is available through a native extension. General source-level recovery is incomplete. |
| Concurrency | Local selection accepts two to 32 distinct integer inboxes. Arbitrary worker-shared payloads and dynamic lock selection have narrower source support than the native APIs. |
| Modules | Conditional integer archives and borrowed-record exports support limited forms. Avoid assuming a stable general binary ABI. |
| Types | Recursive generic tree operations work within supported layouts. Arbitrary polymorphic recursion remains open. |
| Tools | Debugger coverage varies by program shape. Workspace locking handles local dependencies. |
| Tests | Extended checks rely on local processes, loopback access and sanitizer runtimes. Leak detection is disabled in some suites. A passing run does not establish unrestricted leak qualification. |

Use disposable test inputs and a local development environment. Compiler and generated programs run native code. Review untrusted source before running it. For program-specific details see the [implementation profile](../compiler/docs/R102_PROFILE.md).
