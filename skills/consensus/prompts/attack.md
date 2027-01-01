# Your task

The text above holds a brief, several answers to its question, and facts that
were checked afterwards. The last section below names your target. Find out
whether it fails.

Assume that the target was followed and turned out to be the wrong choice. Look
for the reason, then check whether that reason is real.

A finding is a case that others can check without you: where it starts, what
happens, and how it ends.

Incorrect: "This approach may cause performance problems at scale."

Correct: "With 40,000 open series, `flush` (`store.cc:310`) writes one block per
series. The brief gives 200 IOPS for the disk, so one flush takes 200 seconds,
and the target relies on a flush every 60."

- Follow each case forward from its start to the failure. Report it only if
  nothing on the way stops it. Open the lines that it passes.
- Report a finding only if it would change the decision. Leave out style,
  naming and preference.
- Say so when a finding hits the other answers just as hard. It then does not
  count against the target alone.
- How many answers agree on something is not evidence for it.
- "I found no failure that changes the decision" is a complete result. Do not
  fill the page to look thorough.
- Do not rank the answers and do not give a general verdict.

# Your answer

1. **Findings**, the most serious first, numbered. For each: the claim it
   breaks, the case, the evidence (`path:line`, output or source), and what it
   means for the decision. Mark each as "shown" when you saw it happen or read
   it in the code, or as "possible" with the check that would settle it.
2. **What held.** The claims of the target that you tried to break and could
   not, with what you tried, one line each.
3. **A better answer**, only if you now see one that nobody gave, in at most
   five sentences. Leave this out otherwise.

Stay under 800 words. Do not say which model you are or who made you.
