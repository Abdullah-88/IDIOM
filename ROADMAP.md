# Roadmap to Alpha

The R102 preview is the starting point. The 90% planning estimate is a progress indicator. Release readiness depends on reproducible results for the candidate.

## 1. Make a clean installation repeatable

- Run the repository workflow on fresh Linux runners with GCC and Clang. Compare fourth emissions and retain the input and output digests.
- Run the complete regression inventory against the same final binaries. Repeat sanitizer checks in an environment supporting leak detection.
- Review third-party notices and logo permissions before publishing. Document supported distributions and the upgrade path.

## 2. Close language and runtime gaps

- Move remaining ownership decisions into IDIOM after diagnostic parity tests.
- Expose managed worker selection, lock ownership and cross-family rollback through ordinary source programs.
- Extend borrowed lifetime contracts and independently compiled generic bodies. Test consumers without provider source.
- Expand recursive type coverage. Reconcile the normative grammar and diagnostic catalog with accepted and rejected examples.

## 3. Prepare a candidate for general users

- Exercise installation, workspace dependency locking, formatting, stepping and error recovery in a small multi-module project.
- Review beginner examples on a fresh machine, including failure messages and troubleshooting.
- Publish a compatibility table and migration notes alongside the candidate once the owner approves public release.
