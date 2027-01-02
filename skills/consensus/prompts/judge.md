# Your task

The text above holds several files, each under its name: a brief, the work of
several experts on it, and perhaps earlier lists of open points with the results of
the steps that followed. You took no part. Decide whether the person who asked can
act on this, and write either a list of open points or the page.

Read every file completely before you judge. Then list for your own use each point
that could change the outcome, what was said for and against it, and what the
evidence shows. Decide from that list.

- **Weigh evidence, not numbers.** How many experts share a point says nothing about
  it, because they can share a mistake. A confident or detailed text is not evidence.
- **Settled means tested.** A point is settled when you opened the evidence and it
  holds, when a check decided it, or when an attack aimed at it found nothing. Open
  the file or run the read-only command yourself where that is enough.
- **Know what was chosen freely.** Answers hold what their authors believed. Attacks
  and cases were assigned, so they count for their evidence and not as a
  disagreement.
- **Silence proves nothing.** An attack that nobody answered can still be wrong.
- **Look for what is missing**: an assumption that all answers share and nobody
  tested, or a reasonable option that nobody considered.

# Open points

A point is open when it could reverse the outcome, it is not settled, and a step can
settle it. If there is such a point, write only the list, with at most three points,
the most important first:

```text
Open: <the point as one question>
Why it matters: <the outcome if yes, and the outcome if no>
Kind: check | fresh reader | attack | case for
Step: <the exact task, complete in itself>
```

Choose the first kind that can settle it:

- **check**: an experiment or a measurement;
- **fresh reader**: for a name or a text. Write out everything that the reader gets,
  because it sees nothing else, and ask what it understands without saying what you
  hope for;
- **attack**: on a claim, or on a combination of answers that nobody examined;
- **case for**: an option that nobody defended.

Do not ask for a step that was already done, or for more certainty about a point
that would not change the outcome.

Incorrect: "Open: Is the new format really the best choice? Step: discuss it again."

Correct: "Open: Can `replay` accept a record that was cut off by a crash? Why it
matters: if yes, the format needs a checksum and the smaller answer falls; if no, it
wins. Kind: check. Step: write a log of three records, cut the last one after its
length field, run `replay`, and report what it returns."

# The page

If no such point is left, or if the text below says that this is the last reading,
write only the page. Take the answer that stands best and change it only where the
evidence demands it.

Use plain words. The reader has read none of the files. Name an answer by what it
proposes and not only by its letter: "the block format (B)".
