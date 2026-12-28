import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from analyze import analyze, controls, paired, PROVED
import runner
from runner import (PANEL, SMOKE, capture, digest, encode, freeze, invoke, output,
                    parse_fit, parse_score, receipt_path, select, verify)

EXE = Path(os.environ['GENETIK_FIXTURES']).resolve(strict=True)
OK = b'accepted\t2415\t2\t44\t0\t0\t70\t((x0 + 1))\n'


def response(data):
    return dict(exit=0, stdout_hex=data.hex(), stderr_hex='', child_cpu=0.25, elapsed=0.3)


class Width(unittest.TestCase):
    def test_exact_width_and_rejections(self):
        status, work, expr = parse_fit(response(OK))
        self.assertEqual((status, work['max_features'], expr), ('accepted', 70, '((x0 + 1))'))
        for data in [OK.replace(b'70\t', b'70'), OK[:-1], OK+OK, OK.replace(b'70', b'70\t0'),
                     OK.replace(b'accepted', b'residual')]:
            with self.assertRaises(ValueError):
                parse_fit(response(data))
        self.assertIsNone(parse_fit(response(b'residual\t12\t1\t1\t0\t0\t6\t-\n'))[2])
        with self.assertRaises(ValueError):
            parse_score(b'parse\t0\tinf\tinf\n')
        rows = output(invoke(EXE, 'train', SMOKE[0]))
        rejection = parse_score(output(invoke(EXE, 'score', '-', rows, 'bad(x0)')))
        self.assertEqual(rejection['status'], 'parse')
        self.assertIsNone(rejection['l2'])

    def test_refusal(self):
        rows = b'0.2\t0.4\t1\n'*128
        status, _, expression = parse_fit(invoke(EXE, 'solve', '-', rows))
        self.assertIn(status, runner.REFUSALS)
        self.assertIsNone(expression)

    def test_ties_and_rejected_proposals(self):
        c = dict(status='admitted', l2=.25, expression='x1')
        self.assertEqual('x0', select('x0', dict(l2=.25), [c, dict(c, status='residual', l2=0.)]))
        self.assertEqual('x1', select('x0', dict(l2=.5), [c, dict(c, expression='x2')]))

    def test_old_ids_rejected(self):
        for case in (0, 1, 239, PANEL.start-1, PANEL.stop, 96000000, 98000032, 107000240):
            self.assertNotEqual(invoke(EXE, 'train', case)['exit'], 0)

    def test_distinct_schedule(self):
        self.assertEqual(len(set(PANEL)), 240)
        self.assertTrue(set(PANEL).isdisjoint(SMOKE))
        self.assertEqual(sum(i%40 < 24 for i in PANEL), 144)
        # Compare actual stream inputs without touching fresh data or ground truth.
        mask = 2**64-1

        def mix(i, tag, nonce):
            z = ((i ^ nonce)+tag+0x9e3779b97f4a7c15) & mask
            z = ((z ^ (z>>30))*0xbf58476d1ce4e5b9) & mask
            z = ((z ^ (z>>27))*0x94d049bb133111eb) & mask
            return z ^ (z>>31)

        def seeds(i, nonce):
            sample = mix(i, 0x53414d504c45, nonce)
            return [mix(i, t, nonce) for t in (0x434f454646, 0x4e45474154495645, sample,
                                               sample+65536, sample+131072)]

        new = [s for i in PANEL for s in seeds(i, 0x2abd6163c8302ad3)]
        self.assertEqual(len(set(new)), 1200)
        old = [s for i in range(240) for s in seeds(i, 0x91e10da5c79e7b1d)]
        for offset in (96000000, 97000000, 98000000):
            old.extend(s for i in range(offset, offset+240) for s in seeds(i, 0x829b2da328dcc937))
        for offset in (106000000, 107000000):
            old.extend(s for i in range(offset, offset+240) for s in seeds(i, 0xf3c9b8762d41ab52))
        smoke = [s for i in SMOKE for s in seeds(i, 0x2abd6163c8302ad3)]
        self.assertTrue(set(new).isdisjoint(old+smoke))
        for i in SMOKE:
            meta = output(invoke(EXE, 'meta', i)).split(b'\t')
            self.assertEqual(int(meta[4]), seeds(i, 0x2abd6163c8302ad3)[0])

    def test_math_controls(self):
        self.assertEqual(len(controls()), 4)
        def pair(x, y):
            return {'arms': {a: {'identity': {'status': PROVED if p else 'disproved'}}
                             for a, p in [('U', x), ('Z', y)]}}
        result = paired([pair(True, False)]*84 + [pair(False, False)]*10, 'Z')
        self.assertEqual(result['ties'], 10)
        self.assertEqual(result['exact_p'], 2**-83)
        self.assertEqual(paired([pair(True, True)], 'Z')['exact_p'], 1.)


class Retention(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.out = Path(temporary.name)/'sample'

    def test_failed_parse_or_selection_keeps_receipt(self):
        for i, data in zip(SMOKE[:3], (OK, OK.replace(b'70\t', b'70'), OK), strict=True):
            def simulate(binary, mode, *args):
                if mode == 'solve':
                    return dict(response(data), exit=124 if i == SMOKE[2] else 0)
                if mode == 'score':
                    return response(b'parse\t0\tinf\tinf\n')
                return invoke(binary, mode, *args)
            self.out.mkdir(exist_ok=True)
            with patch.object(runner, 'invoke', simulate), self.assertRaises(ValueError):
                capture(EXE, self.out, i, runner.binary_key(EXE))
            import json
            rec = json.loads(receipt_path(self.out, i).read_bytes())
            self.assertEqual((bytes.fromhex(rec['stdout_hex']), rec['child_cpu']), (data, .25))
            with self.assertRaises(FileExistsError):
                capture(EXE, self.out, i, rec['binary'])
            self.assertFalse((self.out/'freeze.json').exists())

    def test_end_to_end_and_tamper(self):
        freeze(EXE, self.out, SMOKE)
        with self.assertRaises(FileExistsError):
            freeze(EXE, self.out, SMOKE)
        with self.assertRaises(ValueError):
            analyze(EXE, self.out)
        summary = analyze(EXE, self.out, SMOKE)
        self.assertEqual(summary['decision'], 'smoke_only')
        self.assertTrue(summary['gates']['native_trials'])
        self.assertTrue(summary['gates']['native_assessment'])
        self.assertGreater(summary['fit_status'].get('accepted', 0), 0)
        self.assertEqual(summary, analyze(EXE, self.out, SMOKE, check=True))
        path = receipt_path(self.out, SMOKE[0])
        path.write_bytes(path.read_bytes()+b' ')
        with self.assertRaisesRegex(ValueError, 'record mismatch'):
            verify(EXE, self.out, SMOKE)

    def test_duplicate_order_and_missing_decision(self):
        self.out.mkdir()
        data = b''.join(encode({'id': i}) for i in (SMOKE[0], SMOKE[0], *SMOKE[2:]))
        (self.out/'training.jsonl').write_bytes(data)
        (self.out/'freeze.json').write_bytes(encode(dict(count=len(SMOKE), binary=runner.binary_key(EXE),
                                                        training=digest(data))))
        with self.assertRaisesRegex(ValueError, 'duplicated'):
            verify(EXE, self.out, SMOKE)


if __name__ == '__main__':
    unittest.main()
