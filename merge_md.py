import sys
from pathlib import Path


def merge_md_files(folder_path: str, output_name: str = "merged.md") -> None:
    folder = Path(folder_path)

    if not folder.is_dir():
        print(f"Error: '{folder_path}' is not a valid directory.")
        sys.exit(1)

    # Find all .md files, sorted alphabetically for predictable output
    md_files = sorted(
        (f for f in folder.iterdir()
         if f.is_file() and f.suffix.lower() in (".md", ".markdown"))
    )

    if not md_files:
        print(f"No .md files found in '{folder_path}'.")
        sys.exit(1)

    output_path = folder / output_name

    # Don't accidentally include a previously generated merged.md
    md_files = [f for f in md_files if f.name != output_name]

    with output_path.open("w", encoding="utf-8") as out:
        for i, md_file in enumerate(md_files):
            if i > 0:
                out.write("\n\n")  # separate files with a blank line

            # Optional: a heading indicating which file this came from
            out.write(f"<!-- Source: {md_file.name} -->\n")

            try:
                content = md_file.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                print(f"Warning: could not decode '{md_file.name}' as UTF-8, skipping.")
                continue

            out.write(content)
            if not content.endswith("\n"):
                out.write("\n")

            print(f"Merged: {md_file.name}")

    print(f"\nDone. Wrote {len(md_files)} file(s) to '{output_path}'.")


# ── Hard-coded path ──────────────────────────────────────────────
FOLDER_PATH = r"/path/to/your/folder"   # <-- edit this line
merge_md_files(FOLDER_PATH)
