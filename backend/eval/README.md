# User-study evaluation

The `example_*` files only show the **format**. They are not study results. Replace them with your real study data.

1. For each participant, save the search they would make in `profiles.json`. Use the same fields as the search form.
2. Show them the homes. They rate each one from 0 to 3 (0 = not for me, 1 = maybe, 2 = good, 3 = would visit). Put the ratings in `ratings.csv`.
3. Run `python evaluate.py eval/profiles.json eval/ratings.csv` from the `backend` folder.

It prints Precision@5 and NDCG@10 for our ranking and for a "cheapest first" baseline, per participant and averaged.
