---
description: Build a service order line list (service id | quantity | reel url) from messy reel text, random quantity per reel inside the range (default 10 to 15), total quantity, asks 2 quick questions first
agent: build
---

Build a service order from the reel list below: one line per reel in the form
`service id | quantity | reel url`, with the quantity drawn randomly inside
the chosen range for every reel.

RAW INPUT BEGINS
$ARGUMENTS
RAW INPUT ENDS

Do exactly this, in this order:

1. FRESH INPUT RULE - this is the most important rule of this command:

   **Never use old input.** Only the raw input from THIS invocation may be
   processed. Never reuse a file from an earlier run, never reuse URLs from an
   earlier message, never reuse the previous batch, and never fall back to
   whatever is already on disk.

   a. Delete the stale temp file first:
      `rm -f /tmp/opencode/lfmt_input.txt`
   b. Write the raw input above to `/tmp/opencode/lfmt_input.txt` using the
      write tool. Copy every character exactly as given - do not summarise,
      reformat, re-order, fix timestamps or strip the tracking parameters
      yourself. The only exception: if the paste arrived as one long line with
      the URLs glued together, split it into one URL per line (nothing else is
      changed, no character is dropped) so the extractor can see every reel.
   c. If the raw input block for this invocation is empty, DO NOT reuse an old
      file and DO NOT continue with the previous batch. Ask the user with the
      **question tool** (not plain chat, not a card) - one call with two
      questions, so the user gets the numbered popup:
      - "How do you want to provide the batch?" - "Paste it in chat
        (Recommended)" / "Give a file path"
      - "How should duplicate reels be handled?" - "Drop duplicates
        (Recommended)" / "Keep every occurrence"
      The user can type their own answer, so if they paste the raw text right
      into the answer, use that text as the raw input for this run and carry on
      immediately. If they choose to paste it in chat, stop and wait for the
      next message, then write it to the temp file and continue from step 2.
      Keep their duplicate answer for step 3.
   d. If the raw input is a single path to an existing file, use that file for
      this run only - skip the write step and pass the path straight to the
      script in step 2.

2. Run the formatter to see what is in the batch:

   ```
   python3 .opencode/scripts/lfmt.py /tmp/opencode/lfmt_input.txt
   
   If that path does not exist, use the absolute path
   `/root/projects/Defaild/.opencode/scripts/lfmt.py`.
```

3. Ask the user 2 quick questions with the **question tool** - one call with two
   questions, so the user gets the numbered popup. Do not ask in plain chat and
   do not use a card. Choose the 2 questions that matter most for THIS batch,
   based on the numbers the script just printed:

   - Question A - quantity range per reel (the script draws a random quantity
     inside the range for each reel, one value per reel):
     - "10 to 15 (Recommended)" - the default range
     - "15 to 20"
     - "Fixed 10 on every reel"
     The user can type any other number or range, for example "12 to 18".
   - Question B - one of these, depending on the batch:
     - if the script says the service ID is missing, ask for the service ID,
       with options "Use 4526" style shortcuts only when the input hints at
       one, otherwise "Leave as MISSING (not recommended)" and let the user
       type the real ID
     - otherwise ask about duplicates: "Drop duplicates (Recommended)",
       "Keep every occurrence"

   Put the recommended option first and label it "(Recommended)".

4. Re-run the script with the answers applied:

   ```
   python3 .opencode/scripts/lfmt.py --service-id ID --qty LO-HI /tmp/opencode/lfmt_input.txt
   ```

   Use `--qty-fixed N` when the user chose a single number, `--balanced` when
   they want the quantities spread evenly instead of plain random, `--seed N`
   to reproduce a draw, and `--keep-dupes` when the user wants duplicates kept.
   Never change a number the user did not ask for.

5. Present the result - the order details in a generative UI card, the order
   lines in a copy-friendly code block:

   a. Show the details with the **oc-ui_show** tool, one card. Write the
      insights in plain readable language - NEVER paste the raw
      "=== LFMT REPORT ===" dump into the card:
      - title "Service Order Lines"
      - a text item that sums it up in one sentence, for example
        "35 reels listed - all unique, 0 duplicates, 0 noise lines skipped."
      - a text item with the count lines, one per line, same wording the
        script printed: Total URL count, Unique reels listed, Duplicates
        skipped, Noise lines skipped, Quantity per reel
      - a callout with the total quantity and the average per reel, for
        example "Total quantity: 414 - avg 11.8 per reel"
      - the order lines as a code body item (language text), one line per
        reel in the form `service id | quantity | reel url`, with NO column
        header row - the table is the code item itself, and the card renderer
        rejects `table` body items, so never use one
      - the line format legend as a text item: service id | quantity | reel url
      - a warning callout when the service ID is MISSING
      - the input example as a code body item (language text); if the raw
        paste arrived as one long line, break the excerpt into one entry per
        line so the card stays readable
      Keep every number exactly as the script printed it - never reword or
      recompute it.
      Only these card body types render in OpenCode Mobile: text, code,
      callout, link. keyValue, list and table are rejected - do not use them.

   b. In the native chat, output the order lines in a ```text code block, one
      `service id | quantity | reel url` line per reel, and nothing else
      inside the block - no column header row, no counts, no legend, no
      prose around it. That block is what the user copies, so it must hold the
      order lines and nothing else. Put the total quantity in one short line
      of prose ABOVE the block (the user always wants to know it), for example
      "Total quantity: 414 (35 reels, avg 11.8 per reel)".

   Do not add lines that are not in the list and do not drop any reel.

6. If the service ID is still MISSING, add a warning callout to the card and
   ask the user for it with the question tool - do not invent one.

7. If the script reports 0 URLs, skip step 3 entirely, say so plainly and show
   the first 5 lines of the raw input so the user can check the format.
