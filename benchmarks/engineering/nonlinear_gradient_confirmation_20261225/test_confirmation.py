import itertools
from collections import Counter
from pathlib import Path
import tempfile
import unittest

import audit
import prepare
import screen


class Checks(unittest.TestCase):
    def test_schedule(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root)/'schedule.tsv'
            prepare.schedule(out)
            self.assertEqual(out.read_bytes(), Path(__file__).with_name('schedule.tsv').read_bytes())
        seeds = [e[0] for e in prepare.plan()]
        self.assertEqual(len(set(seeds)), 72)
        self.assertTrue(set(seeds).isdisjoint(audit.SEEDS))
        streams = [s+d for s in seeds for d in (0, 65536, 131072, 196608, 262144)]
        self.assertEqual(len(set(streams)), len(streams))
        for family in (0, 1):
            order = Counter((e[3], e[0] % 2, tuple(e[4:])) for e in prepare.plan() if e[1] == family)
            self.assertEqual(order, Counter(itertools.product(range(3), range(2),
                                                               itertools.permutations(prepare.ARMS))))

    def test_skeleton(self):
        self.assertEqual(audit.skeleton('(-1)*sin(x2)'), audit.skeleton('1.1*sin(x2)'))
        self.assertNotEqual(audit.skeleton('log(x1)'), audit.skeleton('log(x0)'))

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            audit.index([1, 1], int)

    def test_invalid_template(self):
        for text in ('', 'aa'):
            with self.assertRaises(ValueError):
                prepare.change(text, 'a', 'b')

    def test_existing_dest(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(FileExistsError):
                screen.Monitor(Path(d), 20, 20)

    def test_reserve(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/'data'
            monitor = screen.Monitor(out, 1, 1)
            with self.assertRaises(RuntimeError):
                monitor(['never'], out/'dummy', 6, 30)
            self.assertEqual(list(out.iterdir()), [])

    def test_fake_trials(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)
            calls = []
            for entry in prepare.plan():
                seed = entry[0]

                def fake(argv, path, cpu, wall):
                    name = argv[0].name
                    calls.append(name)
                    if name == 'trace_driver':
                        self.assertEqual(argv[1], str(entry[1]+5))
                        path.write_text(''.join(f'PROPOSAL\t{g}\tdummy\n'*46 for g in range(1, 21)))
                    elif name == 'fresh_pair_screen':
                        self.assertEqual(argv[1], str(entry[1]))
                        folder = argv[-1]/'full'
                        folder.mkdir(parents=True)
                        (folder/f'pair-slots-{seed}.tsv').write_text('seed\tgeneration\trank\tstatus\n'
                            + ''.join(f'{seed}\t{i}\t{j}\tok\n' for i in range(1,21) for j in range(1,9)))
                    else:
                        self.assertEqual(argv[-1], 'fixed-primary')
                        self.assertEqual(argv[2].read_text(), f'{seed}\n')
                        self.assertEqual(argv[3].read_text(), f'{seed}\t6\n')
                        path.write_text(f'seed\tarm\n{seed}\tSdivScale\n')
                        (path.parent/'fit-history.tsv').write_text(
                            'seed\tarm\tgeneration\trank\tstart_mse\tloss_attempts\n'
                            f'{seed}\tSdivScale\t3\t1\t0.5\t40\n')
                    return .1

                screen.trial(dest, dest, entry, fake)
                self.assertEqual(calls[-5:], ['trace_driver','fresh_pair_screen',*entry[4:]])
            self.assertEqual(len(calls), 360)
            with self.assertRaises(FileExistsError):
                screen.trial(dest, dest, entry, fake)


if __name__ == '__main__':
    unittest.main()
