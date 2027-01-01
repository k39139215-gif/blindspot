"""Verify v0.1.0 release bytes, then account separately for working-tree drift."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_MANIFEST = '1d11748a8886605d317b990da571ec983167feba2913d26730988283a63621c8'
ZIP = 'blindspot-0.1.0.zip'
WHEEL = 'blindspot_agent_evals-0.1.0-py3-none-any.whl'
SUMS = 'SHA256SUMS.txt'


def check(value, why):
    if not value:
        raise ValueError(why)


def digest(data):
    return sha256(data).hexdigest()


def inventory(folder):
    return {p.relative_to(folder).as_posix(): digest(p.read_bytes())
            for p in sorted(folder.rglob('*')) if p.is_file()}


def reconcile(manifest, outputs, extract=None):
    raw = manifest.read_bytes()
    check(digest(raw) == EXPECTED_MANIFEST, 'original inventory bytes changed')
    entries = json.loads(raw)
    expected = {PurePosixPath(x['path'].replace('\\', '/')).relative_to('outputs').as_posix():
                x['sha256'].lower() for x in entries}
    check(len(expected) == len(entries) == 47, 'expected 47 unique manifest entries')
    artifacts = {name: digest((outputs / name).read_bytes()) for name in (ZIP, WHEEL, SUMS)}
    check(all(expected.pop(k) == v for k, v in artifacts.items()), 'release artifact drift')
    declared = {name: value for value, name in [line.split() for line in
                (outputs / SUMS).read_text(encoding='utf-8').splitlines()]}
    check(declared == {k: artifacts[k] for k in (ZIP, WHEEL)}, 'v0.1.0 checksum declaration')
    check(all(k.startswith('blindspot/') and '..' not in PurePosixPath(k).parts for k in expected),
          'unexpected manifest member')
    with ZipFile(outputs / WHEEL) as wheel:
        check(wheel.testzip() is None, 'damaged original wheel')
    with ZipFile(outputs / ZIP) as archive:
        names = archive.namelist()
        check(len(names) == 44 and set(names) == set(expected), 'original ZIP inventory')
        # Read verified members as bytes. Never let archive paths choose a destination.
        data = {k.removeprefix('blindspot/'): archive.read(k) for k in sorted(expected)}
    source = {k.removeprefix('blindspot/'): v for k, v in expected.items()}
    check({k: digest(v) for k, v in data.items()} == source, 'original ZIP member drift')
    if extract is not None:
        for path in (outputs / 'blindspot', ROOT):
            check(not extract.resolve().is_relative_to(path.resolve()), 'extract outside source trees')
        extract.mkdir(parents=True, exist_ok=False)
        for name, content in data.items():
            file = extract / name
            file.parent.mkdir(exist_ok=True, parents=True)
            with file.open('xb') as stream:
                stream.write(content)
        check(inventory(extract) == source, 'extraction failed byte comparison')
    traces = sorted(k for k in source if k.startswith('evidence/run/') and k.endswith('.jsonl'))
    check(len(traces) == 5 and all(data[k] == (ROOT / k).read_bytes() for k in traces),
          'v0.2.0 development traces differ from archive')
    tree = inventory(outputs / 'blindspot')
    changed = {name: {'archive': source[name], 'tree': tree[name],
                     'identical_after_lf_normalization': data[name].replace(b'\r\n', b'\n') ==
                        (outputs / 'blindspot' / name).read_bytes().replace(b'\r\n', b'\n')}
               for name in sorted(source.keys() & tree.keys()) if tree[name] != source[name]}
    missing = sorted(source.keys() - tree.keys())
    extra = {k: tree[k] for k in sorted(tree.keys() - source.keys())}
    return {'baseline_manifest_sha256': EXPECTED_MANIFEST,
            'archive': {'status': 'PASS', 'verified_source_files': len(source),
                        'extracted_and_rehashed': len(source) if extract else None,
                        'verified_artifacts': artifacts, 'identical_development_jsonl': traces},
            'working_tree': {'status': 'DRIFT' if tree != source else 'PASS',
                             'unchanged': len(source) - len(changed) - len(missing),
                             'changed': changed, 'missing': missing, 'extra': extra}}


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--outputs', type=Path, default=ROOT.parent)
    parser.add_argument('--extract', type=Path, help='fresh separate folder for verified archived files')
    opts = parser.parse_args()
    print(json.dumps(reconcile(opts.manifest, opts.outputs, opts.extract), indent=2, sort_keys=True))
