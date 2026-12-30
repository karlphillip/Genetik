#!/usr/bin/env python3
import unittest
from contracts import (exact_records, parse_output, validate_hybrid,
                       validate_run_bindings, validate_score_bindings, validate_split_hashes,
                       validate_winner)


def trial(slot, attempts=128, relative=2.0, expression=None):
    e = expression or f"expr{slot}"
    return ("trial", str(100+slot), str(slot), "0.1", "0.2", str(attempts),
            "2", str(relative), str(relative), "3", "seed", "fit", e, "128", "cap")


def output(policy, trials, *, route=None, total=None, route_spent=None, winner=None, prefix=None, pwork=False):
    lines = ["pool\t1", "pool\t2"] + ["\t".join(t) for t in trials]
    if route is not None: lines.append("\t".join(("route", str(len(trials) - int(pwork)), str(route_spent if route_spent is not None else total), str(route))))
    if pwork: lines.append("\t".join(("pwork", str(len(trials)-1)) + tuple("1" for _ in range(15))))
    accepted = [t for t in trials if float(t[7]) <= 1e-12]
    best = min(accepted, key=lambda t: float(t[8])) if accepted else None
    if winner is None: winner = best[12] if best else "."
    if total is None: total = sum(int(t[5]) for t in trials)
    if prefix is None: prefix = best[12] if best else "."
    idx = next((i for i,t in enumerate(trials) if t[12] == winner), -1)
    fields = ("final", "1", "0", str(total), str(idx), winner, "0", "0",
              str(idx if prefix != "." else -1), "0", prefix)
    lines.extend(("\t".join(fields), "peakrss_kib\t1024"))
    return parse_output("\n".join(lines) + "\n", policy)


class Contracts(unittest.TestCase):
    def test_admitted_n_is_preserved(self):
        ts = [trial(i, attempts=50+i, relative=0.0 if i == 2 else 1.0) for i in range(8)]
        n = output("N", ts)
        s = output("S", ts, route=-1, total=n.final[3], winner=n.final[5], prefix=n.final[10])
        u = output("U", ts, route=-1, total=n.final[3], winner=n.final[5], prefix=n.final[10])
        self.assertTrue(validate_hybrid(n, s, 837)["n_admitted"])
        self.assertTrue(validate_hybrid(n, u, 837)["n_admitted"])

    def test_ranked_and_uniform_retry(self):
        attempts = [100,100,128,100,100,100,100,100,128]
        ts = [trial(i, a, 0.1*i + 1) for i,a in enumerate(attempts)]
        n = output("N", ts, total=sum(attempts), winner=".", prefix=".")
        extra = trial(2, 128, 0.0, "better")
        s = output("S", ts+[extra], route=2, total=sum(attempts)+128, route_spent=sum(attempts), winner="better", prefix=".", pwork=True)
        uidx = 2
        u = output("U", ts+[extra], route=uidx, total=sum(attempts)+128, route_spent=sum(attempts), winner="better", prefix=".", pwork=True)
        self.assertEqual(validate_hybrid(n, s, 837)["selected_slot_zero_based"], 2)
        self.assertEqual(validate_hybrid(n, u, 837)["selected_slot_zero_based"], 2)
        with self.assertRaises(ValueError): validate_hybrid(n, output("S",ts+[extra],route=1,total=sum(attempts),winner="better",prefix=".",pwork=True),837)

    def test_short_budget_and_tie_order(self):
        ts = [trial(i,128,1.0) for i in range(8)] + [trial(8,128,1.0)]
        n = output("N", ts, total=1152, winner=".", prefix=".")
        s = output("S", ts, route=-1, total=1152, route_spent=1152, winner=".", prefix=".")
        self.assertEqual(validate_hybrid(n,s,0)["selected_slot_zero_based"],-1)
        # Equal ranked residuals choose original slot order when there is budget.
        ts2 = [trial(i,100,1.0) for i in range(8)]
        ts2[2]=trial(2,128,0.5); ts2[3]=trial(3,128,0.5)
        ts2[4]=trial(4,111,1.0); ts2[5]=trial(5,111,1.0); ts2[6]=trial(6,111,1.0); ts2[7]=trial(7,111,1.0)
        n2 = output("N",ts2,total=900,winner=".",prefix=".")
        s2 = output("S",ts2+[trial(2,128,0.0,"better")],route=2,total=1028,route_spent=900,winner="better",prefix=".",pwork=True)
        self.assertEqual(validate_hybrid(n2,s2,0)["selected_slot_zero_based"],2)

    def test_attempt_and_shape_failures(self):
        ts = [trial(i,128,2) for i in range(8)]
        bad = output("N",ts,total=1024,winner=".",prefix=".")
        with self.assertRaises(ValueError): parse_output("\n".join(["pool\t1","pool\t2"] + ["\t".join(trial(i,129,2)) for i in range(8)] + ["final\t1\t0\t1032\t-1\t.\t0\t0\t-1\t0\t.","peakrss_kib\t1"]),"N")
        with self.assertRaises(ValueError): validate_hybrid(bad, output("S",ts,route=-1,total=1024,winner=".",prefix="."),840)

    def test_identity_sets_reject_missing_duplicate_extra(self):
        exp={(1,"N"),(1,"S"),(1,"U")}
        rec=[{"case":1,"policy":p} for p in "NSU"]
        self.assertEqual(len(exact_records(exp,rec)),3)
        with self.assertRaises(ValueError): exact_records(exp,rec[:-1])
        with self.assertRaises(ValueError): exact_records(exp,rec+[rec[0]])
        with self.assertRaises(ValueError): exact_records(exp,rec+[{"case":2,"policy":"N"}])

    def test_failed_worker_is_not_a_refusal(self):
        schedule=[{"case":1,"family":"f","grid":True,"draw":2,"order":"NSU"}]
        rec=[{"type":"run","case":1,"family":"f","grid":True,"draw":2,"arm_order":"NSU","policy":p,"returncode":0,"train_sha256":"a"*64} for p in "NSU"]
        rec[1]["returncode"] = 1
        rec[1]["failure"] = "exit_1"
        with self.assertRaises(ValueError): validate_run_bindings(schedule, rec)

    def test_training_hash_binding(self):
        schedule=[{"case":1,"family":"f","grid":True,"draw":2,"order":"NSU"}]
        rec=[{"case":1,"family":"f","grid":True,"draw":2,"arm_order":"NSU","policy":p,"returncode":0,"train_sha256":"a"*64} for p in "NSU"]
        validate_run_bindings(schedule,rec)
        rec[1]["train_sha256"]="b"*64
        with self.assertRaises(ValueError): validate_run_bindings(schedule,rec)

    def test_score_binding(self):
        schedule=[{"case":1,"family":"f","grid":True,"draw":2,"order":"NSU"}]
        training=[{"type":"run","case":1,"family":"f","grid":True,"draw":2,"arm_order":"NSU","policy":p,"returncode":0,"train_sha256":"a"*64,"expression":"x","prefix_expression":"x"} for p in "NSU"]
        scores=[{"case":1,"policy":p,"status":"scored","expression":"x","target":"x","restricted_identity":False,"train_sha256":"a"*64} for p in "NSU"]
        scores.append({"case":1,"policy":"N_prefix8","status":"scored","expression":"x","target":"x","restricted_identity":False,"train_sha256":"a"*64})
        self.assertEqual(len(validate_score_bindings(schedule,training,scores)),4)
        scores[-1]["expression"]="wrong"
        with self.assertRaises(ValueError): validate_score_bindings(schedule,training,scores)

    def test_repeated_fixed_assessment_is_not_training_leakage(self):
        train, interp, outside, boundary = (c * 64 for c in "abcd")
        seen_train, seen_assessment = set(), set()
        validate_split_hashes({"train": train, "interpolation": interp,
                               "outside": outside, "boundary": boundary},
                              seen_train, seen_assessment)
        # Two cases may share an exact equation and therefore the same
        # deterministic boundary rows while their random train/test draws differ.
        validate_split_hashes({"train": "e" * 64, "interpolation": "f" * 64,
                               "outside": "0" * 64, "boundary": boundary},
                              seen_train, seen_assessment)

    def test_training_assessment_overlap_and_within_case_duplicate_rejected(self):
        seen_train, seen_assessment = set(), set()
        validate_split_hashes({"train": "a" * 64, "interpolation": "b" * 64,
                               "outside": "c" * 64, "boundary": "d" * 64},
                              seen_train, seen_assessment)
        with self.assertRaises(ValueError):
            validate_split_hashes({"train": "e" * 64, "interpolation": "a" * 64,
                                   "outside": "f" * 64, "boundary": "0" * 64},
                                  seen_train, seen_assessment)
        with self.assertRaises(ValueError):
            validate_split_hashes({"train": "1" * 64, "interpolation": "2" * 64,
                                   "outside": "2" * 64, "boundary": "3" * 64},
                                  seen_train, seen_assessment)

if __name__ == "__main__":
    unittest.main()
