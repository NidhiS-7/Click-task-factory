# Walkthrough demo script (~5 min)

1. `cat features/f03_option_conflicts.py | head -60` - show a spec: instruction, anchored edits, tests, mutants.
2. `python -m factory run` - narrate the 4 stages as they print (baseline numbers, gate results, matrix).
3. `cat output/validation/SUMMARY.md` - nop 0.0 / oracle 1.0 / mutants killed / diversity table.
4. `tree output/tasks/click-03-option-conflicts-with` and `cat .../instruction.md`.
5. `harbor run -p output/tasks/click-03-option-conflicts-with -a nop -k 1 -o /tmp/nop --no-delete -y` then `-a oracle`.
6. Failure case: break an anchor in a spec (change one character of an `old` string) and re-run
   `python -m factory run --only <slug>` to show the loud rejection instead of a silent bad task.
7. Mutation: show `output/validation/<task>/validation.json` -> `mutation.mutants` partial rewards.
