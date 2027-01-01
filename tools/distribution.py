"""Package or verify a local source ZIP and its separately tested wheel, offline."""
from __future__ import annotations

import argparse
from base64 import urlsafe_b64encode
import csv
from email.parser import BytesParser
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
VERSION = '0.2.0'
PREFIX = f'blindspot-{VERSION}'
ARCHIVE = PREFIX + '.zip'
DIST = f'blindspot_agent_evals-{VERSION}'
WHEEL = DIST + '-py3-none-any.whl'
INFO = DIST + '.dist-info/'
SUMS = f'SHA256SUMS-{VERSION}.txt'
TOP = ('.gitattributes', '.gitignore', '.github/workflows/ci.yml', 'LICENSE', 'MANIFEST.in',
       'README.md', 'pyproject.toml')
TYPES = {'blindspot': {'.py', '.json', '.html'}, 'docs': {'.md'},
         'evidence': {'.json', '.jsonl', '.md', '.html', '.txt', '.jpg'},
         'examples': {'.jsonl'}, 'reference': {'.py'}, 'tests': {'.py'}, 'tools': {'.py'}}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sources(root=ROOT):
    """Select project paths explicitly. Never bundle a sibling release or a CLI output folder."""
    paths = [root / name for name in TOP]
    for directory, types in TYPES.items():
        folder = root / directory
        require(folder.is_dir() and not folder.is_symlink(), f'missing source folder {directory}')
        for path in folder.rglob('*'):
            if '__pycache__' in path.parts:
                continue
            require(not path.is_symlink(), f'unexpected symlink {path}')
            if path.is_file():
                require(path.suffix in types, f'unexpected release file {path}')
                paths.append(path)
    output = {}
    for path in paths:
        name = path.relative_to(root).as_posix()
        require(not path.is_symlink() and path.resolve().is_relative_to(root.resolve()), name)
        output[name] = path.read_bytes()
    require(len({k.casefold() for k in output}) == len(paths), 'ambiguous source names')
    return dict(sorted(output.items()))


def verify_wheel(path, data):
    """Compare all shipped code and data, then check the wheel's internal RECORD independently."""
    package = {name for name in data if name.startswith('blindspot/')}
    metadata = {INFO + item for item in ('METADATA', 'WHEEL', 'entry_points.txt', 'licenses/LICENSE',
                                         'top_level.txt', 'RECORD')}
    with ZipFile(path) as wheel:
        names = wheel.namelist()
        require(len(set(names)) == len(names) and set(names) == package | metadata, 'wheel file list')
        require(wheel.testzip() is None, 'wheel CRC')
        for name in package:
            require(wheel.read(name) == data[name], f'wheel differs from source at {name}')
        require(wheel.read(INFO + 'licenses/LICENSE') == data['LICENSE'], 'license mismatch')
        meta = wheel.read(INFO + 'METADATA').replace(b'\r\n', b'\n')
        headers = BytesParser().parsebytes(meta, headersonly=True)
        require(headers['Name'] == 'blindspot-agent-evals' and headers['Version'] == VERSION
                and 'Requires-Dist' not in headers, 'wrong version or unexpected runtime dependencies')
        require(meta.partition(b'\n\n')[2].rstrip(b'\n') == data['README.md'].replace(b'\r\n', b'\n').rstrip(b'\n'),
                'wheel embeds a different README')
        require(wheel.read(INFO + 'entry_points.txt').decode().splitlines() ==
                ['[console_scripts]', 'blindspot = blindspot.cli:main'], 'console entry point')
        record = INFO + 'RECORD'
        rows = list(csv.reader(StringIO(wheel.read(record).decode('utf-8'))))
        require(len(rows) == len(names) and {row[0] for row in rows} == set(names), 'RECORD file list')
        for member, digest, size in rows:
            if member == record:
                require(digest == size == '', 'RECORD self-reference')
                continue
            content = wheel.read(member)
            value = urlsafe_b64encode(sha256(content).digest()).rstrip(b'=').decode('ascii')
            require(digest == 'sha256=' + value and size == str(len(content)), f'RECORD mismatch at {member}')
    return {'package_files': len(package), 'wheel_files': len(names), 'record_hashes': len(names) - 1}


def sums(folder):
    return ''.join(sha256((folder / name).read_bytes()).hexdigest() + '  ' + name + '\n'
                   for name in (ARCHIVE, WHEEL)).encode('ascii')


def verify(folder, root=ROOT):
    expected = sums(folder)
    require((folder / SUMS).read_bytes() == expected, 'SHA-256 manifest mismatch')
    data = sources(root)
    with ZipFile(folder / ARCHIVE) as archive:
        names = archive.namelist()
        require(names == [PREFIX + '/' + name for name in data], 'source ZIP file list or order')
        require(archive.testzip() is None, 'source ZIP CRC')
        for name, raw in data.items():
            require(archive.read(PREFIX + '/' + name) == raw, f'source ZIP mismatch at {name}')
    return {'status': 'PASS', 'version': VERSION, 'source_files': len(data),
            **verify_wheel(folder / WHEEL, data),
            'sha256': {name: digest for digest, name in (line.split() for line in expected.decode().splitlines())}}


def build(folder, root=ROOT):
    """Require a tested wheel and fresh destinations. Files are never replaced."""
    require(not folder.resolve().is_relative_to(root.resolve()), 'use a folder outside the source tree')
    require(not any((folder / name).exists() for name in (ARCHIVE, SUMS)), 'choose a fresh output directory')
    data = sources(root)
    verify_wheel(folder / WHEEL, data)
    with ZipFile(folder / ARCHIVE, 'x') as archive:
        for name, raw in data.items():
            item = ZipInfo(PREFIX + '/' + name, (2026, 12, 31, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, raw, compress_type=ZIP_DEFLATED, compresslevel=9)
    with (folder / SUMS).open('xb') as out:
        out.write(sums(folder))
    return verify(folder, root)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['build', 'verify'])
    parser.add_argument('folder', type=Path, help='external directory containing the tested wheel')
    args = parser.parse_args()
    print(json.dumps((build if args.command == 'build' else verify)(args.folder), indent=2))
