---
description: Extract clean reel URLs from messy chat text, ask 2 quick questions, strip tracking params, report total/unique/duplicate counts and duplicate reel IDs
agent: build
---

Extract the real reel URLs out of the messy text below and report the counts.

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
      `rm -f /tmp/opencode/extract_input.txt`
   b. Write the raw input above to `/tmp/opencode/extract_input.txt` using the
      write tool. Copy every character exactly as given - do not summarise,
      reformat, re-order, fix timestamps or strip the tracking parameters
      yourself. The only exception: if the paste arrived as one long line with
      the URLs glued together, split it into one URL per line (nothing else is
      changed, no character is dropped) so the extractor can see every URL.
   c. If the raw input block for this invocation is empty, DO NOT reuse an old
      file and DO NOT continue with the previous batch. Ask the user with the
      **question tool** (not plain chat, not a card) - one call with two
      questions, so the user gets the numbered popup:
      - "How do you want to provide the batch?" - "Paste it in chat
        (Recommended)" / "Give a file path"
      - "What output style do you want?" - "Clean URLs only (Recommended)" /
        "Reel ID + URL" / "CSV"
      The user can type their own answer, so if they paste the raw text right
      into the answer, use that text as the raw input for this run and carry on
      immediately. If they choose to paste it in chat, stop and wait for the
      next message, then write it to the temp file and continue from step 2.
      Keep their output-style answer for step 3.
   d. If the raw input is a single path to an existing file, use that file for
      this run only - skip the write step and pass the path straight to the
      script in step 2.

2. Run the extractor to see what is in the batch:

   ```
   python3 .opencode/scripts/extract_urls.py /tmp/opencode/extract_input.txt
   
   If that path does not exist, use the absolute path
   `/root/projects/Defaild/.opencode/scripts/extract_urls.py`.
```

3. Ask the user the remaining quick questions with the **question tool** - one
   call, so the user gets the numbered popup. Do not ask in plain chat and do
   not use a card. Skip any question the user already answered in step 1c, and
   ask only what is still missing. Choose the questions that matter most for
   THIS batch, based on the numbers the script just printed:

   - Question A - output style (skip if already answered):
     - "Clean URLs only (Recommended)" - one URL per line
     - "Reel ID + URL" - adds the shortcode in front of each URL
     - "CSV" - id,url rows
   - Question B - duplicates (skip this one only if the script reported 0
     duplicates, and ask instead what they want to do with the list):
     - "Drop duplicates (Recommended)" - unique URLs only
     - "Keep every occurrence" - duplicates stay in the list
     - "Duplicates only" - just show the repeated reels

   Put the recommended option first and label it "(Recommended)". The user can
   always type their own answer, so the options are shortcuts, not a trap.

4. Re-run the script with the flags that match the answers:

   ```
   python3 .opencode/scripts/extract_urls.py [FLAGS] /tmp/opencode/extract_input.txt
   ```

   Flags: `--ids` for ID + URL, `--csv` for CSV, `--keep-dupes` to keep every
   occurrence. Combine them if the user picked both.

5. Present the result - counts and insights in a generative UI card, the reel
   URLs in a copy-friendly code block:

   a. Show the insights with the **oc-ui_show** tool, one card. Write them in
      plain readable language - NEVER paste the raw "=== EXTRACT REPORT ==="
      dump into the card:
      - title "Extract Report"
      - a text item that sums it up in one sentence, for example
        "35 reel URLs found - all unique, 0 duplicates, 0 noise lines skipped."
      - a text item with the count lines, one per line, same wording the
        script printed: Total URL count, Unique URL count, Duplicate URL
        count, Unique reel count, Noise lines skipped
      - duplicates: if there are any, one link item per duplicate reel (label =
        reel id and how many times it appears, url = the clean reel URL) so they
        stay clickable and separate from the main list; if there are none, a
        callout saying every URL in this batch is unique
      - the input example as a code body item (language text); if the raw
        paste arrived as one long line, break the excerpt into one entry per
        line so the card stays readable
      Keep every number exactly as the script printed it - never reword or
      recompute it.
      Only these card body types render in OpenCode Mobile: text, code,
      callout, link. keyValue, list and table are rejected - do not use them.

   b. In the native chat, output ONLY the clean URL list in a ```text code
      block, one URL per line, and nothing else - no counts, no headings, no
      prose around it. That block is what the user copies, so it must hold the
      reel URLs and nothing else.

   Do not add URLs that are not in the list and do not drop any URL.

6. If the script reports 0 URLs, skip step 3 entirely, say so plainly and show
   the first 5 lines of the raw input so the user can check the format.
