import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

# Inline images embedded as base64 (![alt](data:...)): tens of KB of noise per image.
DATA_URI_IMAGE = re.compile(r"!\[([^\]]*)\]\(data:[^)]*\)")


@dataclass(frozen=True)
class Chunk:
    doc: str
    title: str
    heading_path: tuple[str, ...]
    anchor: str
    content: str

    def url(self, base_url: str) -> str:
        return f"{base_url}/{self.doc}#{self.anchor}"


def chunk_markdown(text: str, doc: str) -> list[Chunk]:
    text = DATA_URI_IMAGE.sub(r"[image: \1]", text)  # clean first

    chunks: list[Chunk] = []

    # reader's state — lives for the whole file
    title = ""
    in_fence = False
    pending_anchor: str | None = None
    path: list[str] = []
    seen: dict[str, int] = {}

    # current section's draft — reset at every heading
    current_anchor: str | None = None  # None = no section open yet (the TOC part)
    current_path: tuple[str, ...] = ()
    current_lines: list[str] = []

    def flush() -> None:
        # if a section is open and has non-blank text: freeze the draft into a Chunk, append it
        content = "\n".join(current_lines).strip()

        if current_anchor is not None and len(content) > 0:
            chunks.append(
                Chunk(
                    doc=doc,
                    title=title,
                    heading_path=current_path,
                    anchor=current_anchor,
                    content=content,
                )
            )

    for line in text.splitlines():
        # 1. fence line   → flip in_fence, add the line to the draft
        if line.startswith("```"):
            in_fence = not in_fence
            current_lines.append(line)

            # 2. in_fence     → add the line to the draft, nothing else
        elif in_fence:
            current_lines.append(line)

            # 3. anchor line  → remember it in pending_anchor
        elif m := re.match(r'^<a name="([^"]+)"></a>$', line):
            pending_anchor = m.group(1)

            # 4. "# " title   → remember it in title
        elif line.startswith("# "):
            title = line[2:].strip()

            # 5. heading      → flush(); update path; start a new draft (anchor, path, empty lines)
        elif m := re.match(r"^(#{2,4}) (.+)$", line):
            flush()
            level = len(m.group(1))
            heading = re.sub(r"\s*\{[^}]*\}$", "", m.group(2).strip())
            path = path[: level - 2] + [heading]  # reader's state: update the stack
            current_path = tuple(path)  # draft: freeze a snapshot

            current_anchor = pending_anchor or heading.lower().replace(" ", "-")
            seen[current_anchor] = seen.get(current_anchor, 0) + 1
            if seen[current_anchor] > 1:
                current_anchor += f"-{seen[current_anchor]}"

            pending_anchor = None  # used up
            current_lines = []

            # 6. anything else → add to the draft, if a section is open
        else:
            current_lines.append(line)

    flush()  # the last section
    return chunks


def iter_chunks(
    docs_dir: Path, skip: frozenset[str] = frozenset({"readme", "license"})
) -> Iterator[Chunk]:
    for path in sorted(docs_dir.glob("*.md")):
        if path.stem in skip:
            continue

        yield from chunk_markdown(path.read_text(encoding="UTF-8"), path.stem)
