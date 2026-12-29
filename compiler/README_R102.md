# IDIOM R102 development preview

This Linux x86-64 distribution contains GCC and Clang builds of the compiler, IDIOM source, the native adapter, runtime headers and examples. The R101 review supplies the last numeric estimates. This preview does not designate an Alpha.

From the unpacked distribution run

```sh
sha256sum -c --quiet SHA256SUMS
bin/idiom doctor
bin/idiom run source/examples/r102/select.idiom
bin/idiom run source/examples/r102/tree.idiom
bin/idiom export-lifetime source/examples/r102/lifetime.idiom pair.h FileResource=23 SocketResource=4294967297
```

The request example requires a local process and loopback name resolution. The first readiness index may vary. The two received integers are 42 and 77. The tree example prints 4 and 3 because the edit leaves the original intact. The lifetime command creates a new C header. Use a fresh output path.

## Tests

From source, run the following commands with a C99 compiler, Python 3, pthreads and the Linux sanitizer runtimes installed.

```sh
bash tests/r102/run.sh
python3 -B tests/r102/check.py "$(realpath ../bin/idiom)" gcc
python3 -B tests/r102/check.py "$(realpath ../bin/idiom-clang)" clang
```

The broader tests are in tools/qualify-r102.sh. For a fresh R102 bootstrap, pass tools/bootstrap-r102.sh the extracted R101 distribution and a new output directory. See source/docs/R102_PROFILE.md for language and ABI boundaries. Historical profile hashes apply only to their original distributions.
