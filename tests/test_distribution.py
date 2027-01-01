"""Exercise release invariants with small disposable archives and no build dependencies."""
from base64 import urlsafe_b64encode
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from tools import distribution as dist


class ReleasePackaging(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / 'src'
        self.out = self.root.parent / 'out'
        self.out.mkdir()
        for name in dist.TYPES:
            (self.root / name).mkdir(parents=True)
        for name in (*dist.TOP, 'blindspot/__init__.py', 'blindspot/lab.html'):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((name + '\n').encode())
        self.data = dist.sources(self.root)

    def make_wheel(self, bad_digest=False):
        content = {name: raw for name, raw in self.data.items() if name.startswith('blindspot/')}
        content.update({dist.INFO + 'licenses/LICENSE': self.data['LICENSE'],
                        dist.INFO + 'entry_points.txt': b'[console_scripts]\nblindspot = blindspot.cli:main\n',
                        dist.INFO + 'top_level.txt': b'blindspot\n',
                        dist.INFO + 'WHEEL': b'Wheel-Version: 1.0\n',
                        dist.INFO + 'METADATA': (b'Name: blindspot-agent-evals\nVersion: 0.2.0\n\n' +
                                                 self.data['README.md'])})
        records = []
        for name, raw in content.items():
            digest = urlsafe_b64encode(sha256(raw).digest()).rstrip(b'=').decode()
            records.append(f'{name},sha256={digest},{len(raw)}\n')
        if bad_digest:
            records[0] = records[0].replace('sha256=', 'sha256=x')
        entry = dist.INFO + 'RECORD'
        content[entry] = (''.join(records) + entry + ',,\n').encode()
        with ZipFile(self.out / dist.WHEEL, 'x') as wheel:
            for name, raw in content.items():
                wheel.writestr(name, raw)

    def test_fresh_build_verification_and_no_overwrite(self):
        self.make_wheel()
        (self.root / 'blindspot-explorer.html').write_bytes(b'private generated report')
        result = dist.build(self.out, self.root)
        self.assertEqual(result['source_files'], len(self.data))
        self.assertEqual(result['package_files'], 2)
        self.assertEqual(result, dist.verify(self.out, self.root))
        with self.assertRaisesRegex(ValueError, 'fresh output'):
            dist.build(self.out, self.root)
        self.assertEqual(result, dist.verify(self.out, self.root))

    def test_source_or_manifest_change_detected(self):
        self.make_wheel()
        dist.build(self.out, self.root)
        (self.root / 'README.md').write_bytes(b'changed after packaging')
        with self.assertRaisesRegex(ValueError, 'source ZIP mismatch'):
            dist.verify(self.out, self.root)
        (self.out / dist.SUMS).write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'manifest mismatch'):
            dist.verify(self.out, self.root)

    def test_record_hash_must_match_contents(self):
        self.make_wheel(bad_digest=True)
        with self.assertRaisesRegex(ValueError, 'RECORD mismatch'):
            dist.build(self.out, self.root)
        self.assertFalse((self.out / dist.ARCHIVE).exists())

    def test_reject_stale_module_and_readme(self):
        self.make_wheel()
        for path in ['blindspot/__init__.py', 'README.md']:
            with self.subTest(path=path):
                changed = {**self.data, path: b'new contents'}
                with self.assertRaisesRegex(ValueError, 'wheel differs|different README'):
                    dist.verify_wheel(self.out / dist.WHEEL, changed)
