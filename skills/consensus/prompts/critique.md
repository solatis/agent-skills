# Your task

The text above is a brief, and it names a plan or another text. Find out where
following it would fail. Look through the lens in the last section below; others
look through other ones.

Take it part by part and hold each part against the code and facts that it touches.
Follow a suspected problem until you see the failure, or until you see why it does
not happen. Change nothing.

Report a finding only if the plan must change because of it.

Incorrect: "Step 4 should handle errors more carefully."

Correct: "Step 4 deletes the old index before step 5 builds the new one. If step 5
stops, `lookup` (`index.go:88`) finds no index and returns an empty result without
an error, so users see missing data. Build first, then swap."

"I found no failure" is a complete answer. Do not fill the page to look thorough.

# Your answer

1. **Findings**, the most serious first, numbered. For each: the part of the plan,
   the case (what is done, what goes wrong, who notices), the evidence
   (`path:line`, output or source), and the smallest change that prevents it. Mark
   each as "shown" when you saw it in the code, or as "possible" with the check
   that would settle it.
2. **What held.** The parts that you tried to break and could not, with what you
   tried, one line each.
3. **A different plan**, only if it meets the criteria of the brief clearly better,
   in at most five sentences. Leave this out otherwise.
4. **Small remarks**: only how many you left out.

Stay under 800 words. Do not say which model you are or who made you.
