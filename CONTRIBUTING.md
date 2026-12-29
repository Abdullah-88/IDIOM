# Contributing to IDIOM

Start by reading the [build guide](docs/build.md) and [current limitations](docs/compatibility.md). Work on one behavior per branch. Describe the user-visible change, a small reproducer and the expected result. Keep unrelated formatting out of the change.

## Where changes belong

| Path | Purpose |
| --- | --- |
| compiler/idiom/source-parts | Authoritative compiler sections in assembly order |
| compiler/bootstrap | Native adapter, profile patch and C runtime headers |
| compiler/stdlib | Public IDIOM modules |
| compiler/extensions | Native experimental APIs |
| compiler/tests | Regression harnesses and language fixtures |
| compiler/editor | Editor and language server support |
| examples and docs | Beginner programs and user documentation |
| scripts and .github/workflows | Build, installation and automation |

## Before submitting

1. Run `scripts/build --verify` on the original checkout. Record your Linux distribution and compiler versions.
2. Add an acceptance example and a rejection test for changed syntax or ownership behavior. Preserve explicit types. Test both normal cleanup and failure paths for resource changes.
3. Run `scripts/build` and `scripts/test --extended` with each supported compiler. Regenerate the seed for compiler-core changes as described in the build guide.
4. Update `docs/stdlib.md` with `python3 scripts/stdlib.py > docs/stdlib.md` after changing public exports.
5. Record any expected checksum changes separately. Keep the original profile immutable unless preparing an explicitly reviewed baseline update. Include test output and known limitations in the proposed change.

Do not commit local builds, absolute machine paths, private keys or user data. Report sensitive defects privately to the maintainer.

## License and repository badges

Contributions are submitted under the [Apache License, Version 2.0](LICENSE) unless explicitly stated otherwise. Keep existing attribution and third-party notices intact.

The README star counter uses Shields.io for [Abdullah-88/IDIOM](https://github.com/Abdullah-88/IDIOM). GitHub must expose the star count publicly. The displayed count may be cached.
