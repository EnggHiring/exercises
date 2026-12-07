<!-- Template: workspace.py keeps only the sections that apply to the candidate and removes these markers. It's used
     by exercise.py in the public repo (candidates set up their own folder) and make_candidate_zip.py in the kit.
     Conditions: db (the folder has store.db), check (an acceptance check applies),
     check-file (the check reads findings.json), check-url (the check calls GET /findings),
     zip (we built the folder and sent it as a zip). "!x" means "not x". -->
# How this works

Thanks for spending time on this. Instead of puzzle-style coding questions, we'll work on a small, realistic exercise together in a 90-minute live coding session. We care far more about how you think and how you build than about speed, and **finishing isn't expected**.

**Everything happens on your laptop**, with your own tools, while you share your screen. We don't run anything on our side.

## The short version

1. **Read `README.md`:** that's the exercise. It describes where the work is heading and the steps we'll take to get there.
2. **We build it together, one step at a time.** When you finish a step, we give you the next one. We stop wherever the time runs out.
3. **Near the end** we'll make a small change together, and talk about what it would take to run this for real.

Think out loud as you go: what you're trying, what you're unsure about, what you'd check. That's what we're here to see.

## The data

Everything is synthetic: a made-up online store, with no real people and no data from our company. Read `data/README_DATA.md` early: it describes the data and the rules you need. When it and your intuition disagree, follow the README, and tell us if you think the README is wrong.
<!-- if db -->

You don't need to install a database: `store.db` is a SQLite file your language can open directly. The README says how.
<!-- end -->

The data files aren't committed to git (`.gitignore` leaves them out): they're large, and they don't change while you work.
<!-- if !zip -->

**Your data was generated on your laptop** when you ran `exercise.py start`, from a random seed (it's in `data/SEED`). The same seed always makes the same data. Near the end of the session we'll give you a new seed and ask you to make fresh data with it, from the exercises repo you cloned:

```bash
python3 exercise.py new-data <path to this folder> --seed <number>
```

Then you rerun your code on it. Code that follows the rules works on any data from the same generator.
<!-- end -->

## AI tools are welcome

Use Copilot, ChatGPT, Claude or anything else, the same way you would at work. We use them too. What we ask: you understand and can explain every line, including what AI wrote, and you check what it gives you.

## Git

This folder is already a git repository, with our files in one first commit. You don't need GitHub or any account. Commit as you go if that's how you like to work: small steps are nice to see, but it's up to you.

<!-- if check -->
## Checking your results

Once your code writes findings, you'll run our acceptance check. It compares your results with the right answers for your data, rule by rule, without showing the answers, so you can use it like a test suite. Anything it flags is a conversation, not a fail.

<!-- if zip -->
We'll paste a key in the chat when you get there: save it in this folder as `acceptance_key.json` (it's git-ignored, so it won't be committed). Then:
<!-- end -->
<!-- if !zip -->
`acceptance_key.json` in this folder is the key for your data (it's git-ignored). Run:
<!-- end -->

<!-- if check-file -->
```bash
python3 tools/dqcheck.py findings -key acceptance_key.json -file findings.json
```
<!-- end -->
<!-- if check-url -->
```bash
python3 tools/dqcheck.py findings -key acceptance_key.json -url http://localhost:8080/findings
```
<!-- end -->

On Windows, use `py` in place of `python3`.
<!-- if !zip -->
After `new-data`, the key is replaced too: rerun your code before the check.
<!-- end -->

<!-- end -->
## What we look for

- **Correct results.** It's better to do less well than more badly.
- **Clear code** that a teammate could pick up.
- **Tests** that would catch a real mistake.
- **Sound judgement:** handling money exactly, getting time windows right, coping with the edge cases in the data, knowing what you left out.
- **Clear communication:** saying what you're doing and why, and what you'd do with more time.

We don't care about frameworks, how many lines you write, how far you get, or whether the code is fancy.

## Fair play

- Please don't publish your solution: it would spoil the exercise for the people after you.
- Need more time, an accommodation, or a different format? Ask the recruiter. That's always fine and never counts against you.
