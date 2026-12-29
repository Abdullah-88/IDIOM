# Build, install and reproduce

Start at the checkout root on Linux x86-64. Use Bash, GNU coreutils, patch, gzip, diffutils, Python 3.10+, a C99 compiler, libc development headers and pthreads. The extended tests use GCC and Clang with AddressSanitizer and UndefinedBehaviorSanitizer runtimes. On Ubuntu the usual packages include build-essential, clang, libclang-rt-dev, patch, gzip and python3.

## Offline build

```sh
CC=gcc scripts/build --verify
scripts/test
CC=clang scripts/build --verify
CC=clang scripts/test --extended
```

Builds replace the previous local build. The default compiler is GCC. Set `IDIOM_CC=clang` when running IDIOM to select Clang for user programs. To inspect generated C use `build/bin/idiom emit examples/hello.idiom build/hello.c`.

The build checks the assembled IDIOM source, expands the R102 C seed, applies the native profile patch with zero fuzz and verifies both C digests. It then compiles the adapter, installs the runtime and standard library into the build tree and builds the table utility. The optional `--verify` flag checks the upstream R102 profile inventory. Preserve LF bytes when editing checksum-controlled inputs.

## Installing locally

```sh
scripts/install "$HOME/.local/idiom-r102"
export PATH="$HOME/.local/idiom-r102/bin:$PATH"
idiom version --verbose
idiom doctor
```

Installation copies the existing build, building first when absent. Use a fresh destination. To uninstall, remove only the dedicated installation directory and its PATH entry. To clean a checkout, remove the generated `build/` directory.

## Reproduce the fixed point

```sh
CC=gcc scripts/bootstrap
CC=clang scripts/bootstrap
```

Each run verifies the pinned checkout, builds three compiler generations and compares the executable bytes within that toolchain. Each generation emits the next C file. Files 2, 3 and 4 must match file 1. Compare the two printed fourth-emission digests across compilers. Expect several minutes and several hundred MB of temporary storage per run. Results remain in separate `build/bootstrap.*` directories.

## Seed provenance and trust

The compressed C source was emitted from R102 `compiler/idiom/compiler.idiom` with the R101 GCC-built IDIOM compiler. The expected digests come from the R102 `compiler/idiom/PINS.json` entries for generation1.c and profile1.c. The original history references an obsolete executable seed omitted here. Check the actual R101 compiler pair with `compiler/tests/r102/seeds.sha256` from its extracted package root.

With an independently obtained R101 package, set R101_ROOT to its absolute path and run

```sh
cd compiler
tools/bootstrap-r102.sh "$R101_ROOT" ../build-from-r101
```

Use a new output directory. This historical path emits from both R101 binaries before building R102. The default checkout uses the committed C seed and requires no previous binary. A matching digest proves byte identity with the pinned artifact. Independently review seed provenance before trusting a compiler.

## Editing the compiler

The quick build always uses the pinned seed. Changes to IDIOM compiler sources require regenerating C. Edit `compiler/idiom/source-parts/*.part`, refresh their ordered SHA256SUMS, reassemble with `compiler/tools/assemble-native-source.sh` and emit the assembled compiler with a known working compiler. Review the generated diff, profile patch and digests before updating the seed. A changed source must go through fixed-point verification before release.
