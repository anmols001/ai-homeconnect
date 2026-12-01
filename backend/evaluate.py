"""Offline ranking metrics for the user study: our ranking vs a 'cheapest first' baseline.

Inputs:
  profiles.json  {"P01": {search profile, same fields as POST /recommend}, ...}
  ratings.csv    participant,listing_id,relevance   (0 not for me, 1 maybe, 2 good, 3 would visit)
Listings a participant did not rate count as 0. Precision@5 counts relevance >= 2 as relevant.
Run: python evaluate.py eval/example_profiles.json eval/example_ratings.csv
"""
import csv
import json
import sys
from math import log2

from scoring import PERSONAS, passes, recommend

RELEVANT = 2


def precision_at_k(ranked, rel, k=5):
    return sum(rel.get(i, 0) >= RELEVANT for i in ranked[:k]) / k


def dcg(gains):
    return sum(g / log2(i + 2) for i, g in enumerate(gains))


def ndcg_at_k(ranked, rel, k=10):
    ideal = dcg(sorted(rel.values(), reverse=True)[:k])
    return dcg([rel.get(i, 0) for i in ranked[:k]]) / ideal if ideal else 0.0


def rankings(listings, profile):
    p = {**profile, "weights": profile.get("weights") or PERSONAS.get(profile.get("persona") or "young_professional")}
    ours = [r["listing"]["id"] for r in recommend(listings, p, limit=50)]
    baseline = [l["id"] for l in sorted((l for l in listings if passes(l, p)), key=lambda l: l["price"])]
    return ours, baseline


def evaluate(listings, profiles, ratings):
    per = []
    for pid, profile in profiles.items():
        rel = ratings.get(pid, {})
        ours, base = rankings(listings, profile)
        per.append({"participant": pid, "ours_p5": precision_at_k(ours, rel), "baseline_p5": precision_at_k(base, rel),
                    "ours_ndcg10": ndcg_at_k(ours, rel), "baseline_ndcg10": ndcg_at_k(base, rel)})
    mean = {k: sum(r[k] for r in per) / len(per) for k in per[0] if k != "participant"} if per else {}
    return per, mean


def load_ratings(path):
    out = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["participant"].strip(), {})[int(r["listing_id"])] = int(r["relevance"])
    return out


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python evaluate.py profiles.json ratings.csv")
    from accounts import init_db
    from listings import init_listings, load
    init_db()
    init_listings()
    per, mean = evaluate(load(), json.loads(open(sys.argv[1]).read()), load_ratings(sys.argv[2]))
    print(f"{'participant':<12}{'ours P@5':>10}{'base P@5':>10}{'ours NDCG@10':>14}{'base NDCG@10':>14}")
    for r in per:
        print(f"{r['participant']:<12}{r['ours_p5']:>10.2f}{r['baseline_p5']:>10.2f}{r['ours_ndcg10']:>14.2f}{r['baseline_ndcg10']:>14.2f}")
    print(f"{'MEAN':<12}{mean['ours_p5']:>10.2f}{mean['baseline_p5']:>10.2f}{mean['ours_ndcg10']:>14.2f}{mean['baseline_ndcg10']:>14.2f}")
