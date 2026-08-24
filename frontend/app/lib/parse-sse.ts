/** Parse Server-Sent Event `data:` lines from a growing text buffer. */
export function parseSseBuffer(buffer: string): { events: unknown[]; rest: string } {
  const events: unknown[] = [];
  let rest = buffer;

  let splitAt = rest.indexOf("\n\n");
  while (splitAt !== -1) {
    const block = rest.slice(0, splitAt);
    rest = rest.slice(splitAt + 2);

    for (const line of block.split("\n")) {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith(":")) continue;
      if (!trimmed.startsWith("data: ")) continue;
      events.push(JSON.parse(trimmed.slice(6)));
    }

    splitAt = rest.indexOf("\n\n");
  }

  return { events, rest };
}
