#!/usr/bin/env python3
"""Format a source tree into a new directory or check it without writing to the project."""
import argparse
import difflib
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('compiler', type=Path)
    cli.add_argument('project', type=Path)
    cli.add_argument('output', type=Path, nargs='?')
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument('--check', action='store_true')
    modes.add_argument('--diff', action='store_true')
    cli.add_argument('--jobs', type=int, default=1)
    args = cli.parse_args()
    if not 1 <= args.jobs <= 16:
        cli.error('choose between 1 and 16 jobs')
    if bool(args.output) == (args.check or args.diff):
        cli.error('choose an output directory, --diff or --check')
    root = args.project.resolve(strict=True)
    compiler = args.compiler.resolve(strict=True)
    dest = args.output.absolute() if args.output else None
    if not root.is_dir():
        cli.error('expected a project directory')
    if dest and (dest.resolve().is_relative_to(root) or os.path.lexists(dest)):
        cli.error('use a new output directory outside the project')
    sources = []
    for path in sorted(root.rglob('*')):
        if path.is_symlink() and (path.is_dir() or path.suffix == '.idiom'):
            cli.error(f'symbolic link in source tree {path}')
        if path.suffix == '.idiom' and not path.is_dir():
            if not path.is_file() or path.resolve() != path:
                cli.error(f'expected a regular file at {path}')
            sources.append(path)
    if not sources:
        cli.error('empty project')
    with tempfile.TemporaryDirectory(dir=dest.parent if dest else None) as temp:
        stage = Path(temp)/'sources'

        def render(path):
            relative = path.relative_to(root)
            target = stage/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            raw = path.read_bytes()
            candidate = path
            # The line-oriented extension parser requires clean line endings.
            if any(x in raw for x in (b'\n        graph', b' start task connect at ',
                                      b' to move ', b' of type ProcessHandle ', b' of type DnsRequest ')):
                candidate = Path(temp)/'inputs'/relative
                candidate.parent.mkdir(parents=True, exist_ok=True)
                candidate.write_bytes(b'\n'.join(line.rstrip(b' \t') for line in raw.split(b'\n')))
            for flags in ([candidate, '-o', target], ['--check', target]):
                result = subprocess.run([compiler, 'fmt', *flags], capture_output=True, timeout=60)
                if result.returncode:
                    detail = result.stderr.decode(errors='replace').strip()
                    raise ValueError(f'format or idempotence check failed for {relative} {detail}')
            if path.read_bytes() != raw:
                raise ValueError(f'source changed during formatting {relative}')
            data = target.read_bytes()
            if raw == data:
                return ''
            if not args.diff:
                return str(relative)+'\n'
            patch = difflib.unified_diff(raw.decode().splitlines(True), data.decode().splitlines(True),
                                         fromfile='a/'+relative.as_posix(), tofile='b/'+relative.as_posix())
            return ''.join(line if line.endswith('\n') else line+'\n\\ No newline at end of file\n' for line in patch)

        try:
            with ThreadPoolExecutor(max_workers=args.jobs) as pool:
                results = list(pool.map(render, sources))
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            cli.error(str(exc))
        if not dest:
            print(''.join(results), end='')
            return int(any(results))
        if os.path.lexists(dest):
            cli.error('output appeared during formatting')
        stage.rename(dest)
    print(f'Formatted {len(sources)} IDIOM files')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
