# Project rules - Defaild

## Skills

The skills are GLOBAL, not project-scoped: they live in `/root/.agents/skills`
with `skills-lock.json` beside it. `/root/.oc-opencode2/config/opencode/skills`
is a symlink to that folder. They are advertised in every project.

Skills are not slash commands - they never appear in the `/` popup. Load one
explicitly with `@skill-id` (for example `@grilling`), or when it is clearly
relevant let the agent load it with the skill tool.

## Slash commands

`/extract` and `/Vfmt` live in `.opencode/commands/`, with their parsers in
`.opencode/scripts/`. Global copies live in the global config folder under
`/root/.oc-opencode2/config/opencode/` and are available everywhere.

### Fresh input rule (never reuse old input)

- Only the raw input from the CURRENT invocation may be processed.
- Never reuse a temp file from an earlier run, URLs from an earlier message,
  the previous batch, or anything left on disk.
- Always delete the stale temp file (`rm -f`) before writing the new input.
- If the current input is empty, stop and ask the user - do not fall back to
  an earlier batch and do not invent URLs.
- A file path given by the user is valid for that run only.

### Behaviour

- Both commands run the parser first, then ask the user 2 quick questions with
  the `question` tool (one call, two questions, so the numbered popup shows),
  then re-run the parser with the matching flags: `--ids`, `--csv`,
  `--keep-dupes`.
- Reports must be presented verbatim: counts, duplicate reels as clickable
  links in their own section, and the URL list inside its ```text code block
  with the count as the first line.
- Never invent a service ID. If it is missing, say so and ask.
