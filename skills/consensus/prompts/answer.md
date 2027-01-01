# Your task

The text above is a brief. Give your own answer to its question.

Work in this order:

1. Read the files the brief names, and the callers and dependencies they lead
   to. Change nothing.
2. Look for what the brief gets wrong or leaves out. Where a file contradicts
   the brief, follow the file.
3. Compare the real candidates under the criteria of the brief. Leaving things
   as they are is a candidate where that is possible.
4. Open the line, or run the read-only command, behind each claim that your
   answer rests on.
5. Decide last, and write the decision first.

If the brief states a proposition, answer when it holds, when it does not, and
whether it holds here. If it describes a problem, rank the likely causes and
name the cheapest test that tells the first ones apart.

A claim is something that a reader can check.

Incorrect: "The current format does not handle torn writes well."

Correct: "`wal.c:212`: `append` writes the length before the payload and stores
no checksum. After a crash between the two, `replay` accepts a record that is
partly garbage."

# Your answer

1. **Answer.** What to do or believe, in at most three sentences.
2. **What it rests on.** Numbered claims, each with its evidence: `path:line`,
   the output of a command, or a source. Mark a claim that you could not check
   as "not checked", and say what would settle it.
3. **The best argument against it**, and why that does not win.
4. **What would change it.** The facts or conditions under which you would
   answer differently.
5. **The brief.** What it gets wrong or leaves out, or "nothing found".

Stay under 1,000 words. Do not repeat the brief. Do not say which model you are
or who made you. Nobody can answer questions while you work: where something is
unclear, state what you assumed.
