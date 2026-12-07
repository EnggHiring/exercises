# Coding exercises

These are the exercises we use in our coding interviews: small, realistic pieces of work on a made-up online store's
data. We do them together in a 90-minute live coding session, on your own laptop: you set up your exercise from this
repo at the start of the session. There's nothing to download from us and nothing to send back.

## Getting started

We'll do this together at the start of the session. You need **Python 3.9 or later**, **git**, your language's
toolchain and an editor, whatever language you build in.

```bash
git clone https://github.com/EnggHiring/exercises.git
cd exercises
python3 exercise.py start
```

It asks for what we tell you in the session: the exercise, the grade and your language (where there's a starter).
Then it creates your exercise folder next to this repo, with **data generated just
for you** on your laptop (about 30 seconds). Open `CANDIDATE_GUIDE.md` in that folder first: it says how everything
works.

On Windows, use `py` in place of `python3`.

## The exercises

| Exercise | What it is | Grades |
|---|---|---|
| `order-audit` | Check a store's data against its business rules | Intern to senior engineer |
| `event-processor` | Process an order-event feed: duplicates, damaged lines, state, restarts | Intern to senior engineer |
| `order-desk` | A small app on the same data: frontend, backend or full-stack track | Engineer |

The grades are `intern`, `fresh-graduate`, `engineer` and `senior-engineer`. The exercise texts are in `exercises/`: `order-audit/engineer.md`,
`fullstack/engineer-backend.md` and so on.

## Fresh data

Near the end of the session we'll give you a new seed and ask you to make fresh data with it, then run your code on it:

```bash
python3 exercise.py new-data ../order-audit-engineer --seed 4821
```

Your code should work on any data from the same generator, not just the data you built it on.

## Good to know

- **AI tools are welcome**, the same way you'd use them at work. We'll ask you to explain and change your code, so
  make sure you understand what it writes.
- **Finishing isn't expected.** We build one step at a time and stop wherever the time runs out: how you work
  matters more than how far you get.
- **Everything is synthetic:** a made-up store, no real people, nothing from any real company.
- **Please don't publish your solution.** It would spoil the exercise for the people after you.

## What's in this repo

| Path | What it is |
|---|---|
| `exercise.py` | Sets up your exercise folder and makes fresh data |
| `exercises/` | The exercise texts, the starters and the candidate guide |
| `lib/` | The data generator and the acceptance check that `exercise.py` uses |
