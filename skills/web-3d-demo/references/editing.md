# Editing a long generated scene file

A scene file grows past a thousand lines of geometry; a wrong edit is expensive.

- Make surgical edits: the exact old text and the new text, with an assertion that the old
  text was found exactly once before writing. It fails loudly instead of corrupting silently.
- Write files with the file-writing tool, not through a shell heredoc. On Windows a heredoc
  mangles accented characters, can truncate long input, and eats backslash escapes.
- An eaten escape is the costly trap: a `\n` inside a string literal arrives as a real
  newline and the file no longer parses; inside the text you match, the match silently
  fails and the script reports success with no edit made. Hence the assertion.
- Rebuild after every patch and read the build output: an unescaped apostrophe in a UI
  string breaks the bundle.
