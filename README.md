<p align="center"><img src="docs/assets/idiom.webp" alt="IDIOM" width="420"></p>

# IDIOM

[![License Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
<!-- idiom-stars -->
[![GitHub stars](https://img.shields.io/github/stars/Abdullah-88/IDIOM?style=social)](https://github.com/Abdullah-88/IDIOM/stargazers)
<!-- /idiom-stars -->

IDIOM is an explicitly typed programming language with English-like statements. Its compiler is written in IDIOM and emits C99. A native adapter and runtime provide platform services.

**R102 · Development preview · Linux x86-64**  
[Start here](docs/tutorial.md) · [Language guide](docs/language.md) · [Standard library](docs/stdlib.md) · [Build and bootstrap](docs/build.md) · [Limitations](docs/compatibility.md)

```text
module Total contains
    routine main of type action implements
        create mutable total of type integer set to 0
        for number of type integer from 1 to 5 loop
            set total to total plus number
        show total
```

## Run your first program

On Linux x86-64 with GCC, Bash, GNU build utilities, patch, gzip and Python 3.10 or newer, run these commands from the repository root.

```sh
scripts/build --verify
build/bin/idiom run examples/total.idiom
```

The result is **15**. The loop visits both endpoints. The compiler ships as source and a compressed C bootstrap seed. Building requires no previous IDIOM installation.

```sh
scripts/test
scripts/install "$HOME/.local/idiom-r102"
export PATH="$HOME/.local/idiom-r102/bin:$PATH"
idiom doctor
```

Use a new directory for installation. The compiler needs its adjacent `share/idiom` tree and a C compiler to build programs.

## Explore

| Goal | Starting point |
| --- | --- |
| Learn the syntax | [Four short programs](docs/tutorial.md) |
| Work with immutable trees | [Replace a subtree](compiler/examples/r102/tree.idiom) |
| Combine process and channel readiness | [Async example](compiler/examples/r102/select.idiom) |
| Understand ownership and lifetimes | [R102 implementation profile](compiler/docs/R102_PROFILE.md) |
| Work on the compiler | [Contributing](CONTRIBUTING.md) and [roadmap](ROADMAP.md) |

The repository preserves the compiler's internal layout under `compiler/` for existing relative imports, regression fixtures and checksum manifests. Start with the top-level scripts. Older tools and tests document earlier development stages.

## Project status

This is a repository preparation snapshot. The supported environment and outstanding qualification work are listed in [compatibility](docs/compatibility.md).

## License

IDIOM source code and documentation are licensed under the [Apache License, Version 2.0](LICENSE). The IDIOM logo is excluded from this grant. Existing third-party notices and terms remain in place.
