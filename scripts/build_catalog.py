#!/usr/bin/env python3
"""
Build / sync the font catalog CSV for the font-pick skill.

Modes:
  --full         Walk the entire fonts folder and rebuild catalog.csv from scratch.
  --sync         (default) Compare current files vs CSV; add new entries, drop missing ones.
  --check-only   Print diff counts and exit without writing.

CSV columns: path, family, style, vendor_folder, script, category_guess, weight_guess, tags
- `.ttc` faces are recorded as `<file>#<face_index>` in `path`.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import subprocess
import sys
from pathlib import Path

FONTS_ROOT = Path(
    os.environ.get("FONT_PICK_ROOT", str(Path.home() / "Library" / "Fonts"))
)
SKILL_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = SKILL_ROOT / "data" / "catalog.csv"

EXTS = {".otf", ".ttf", ".ttc", ".woff", ".woff2"}

COLUMNS = [
    "path",
    "family",
    "style",
    "vendor_folder",
    "script",
    "category_guess",
    "weight_guess",
    "tags",
]


def ensure_fonttools() -> None:
    try:
        import fontTools  # noqa: F401
    except ImportError:
        print("[font-pick] fonttools not installed; installing to user site...", file=sys.stderr)
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "--user", "--quiet", "fonttools"]
        )


def list_font_files(root: Path) -> list[Path]:
    out: list[Path] = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            ext = os.path.splitext(name)[1].lower()
            if ext in EXTS:
                out.append(Path(dirpath) / name)
    return out


def guess_category_from_name(name: str) -> str:
    n = name.lower()
    rules = [
        (r"\b(mono|mono\s?spaced|typewriter|courier)\b", "mono"),
        (r"\b(script|brush|hand|signature|calligra|cursive|chancery)\b", "script"),
        (r"\b(handwritten|handwriting|marker|crayon|chalk)\b", "handwriting"),
        (r"\b(display|poster|headline|deco|outline|stencil|shadow|inline|engraved)\b", "display"),
        (r"\b(serif|times|garamond|caslon|baskerville|bodoni|didot|minion|mincho|明朝)\b", "serif"),
        (r"\b(sans|gothic|grotesk|grotesque|helvetica|futura|avenir|din|ゴシック|角ゴ|丸ゴ)\b", "sans"),
    ]
    for pat, cat in rules:
        if re.search(pat, n):
            return cat
    return "unknown"


def guess_weight_from_name(name: str) -> str:
    n = name.lower()
    table = [
        ("thin", "thin"),
        ("hairline", "thin"),
        ("ultralight", "thin"),
        ("extralight", "light"),
        ("light", "light"),
        ("book", "regular"),
        ("regular", "regular"),
        ("medium", "regular"),
        ("demibold", "bold"),
        ("semibold", "bold"),
        ("bold", "bold"),
        ("heavy", "black"),
        ("black", "black"),
        ("ultra", "black"),
        ("extrabold", "black"),
    ]
    for kw, w in table:
        if kw in n:
            return w
    return "regular"


def guess_script_from_cmap(cmap_chars: set[int]) -> str:
    has_jp = any(
        0x3040 <= c <= 0x30FF or 0x4E00 <= c <= 0x9FFF or 0x3400 <= c <= 0x4DBF
        for c in cmap_chars
    )
    has_latin = any(0x0041 <= c <= 0x007A for c in cmap_chars)
    if has_jp and has_latin:
        return "mixed"
    if has_jp:
        return "japanese"
    return "latin"


def category_from_panose(panose) -> str | None:
    # PANOSE family kind: 2=Latin Text, 3=Latin Hand Written, 4=Latin Decorative, 5=Latin Symbol
    try:
        family_kind = panose.bFamilyType
        serif_style = panose.bSerifStyle
    except AttributeError:
        return None
    if family_kind == 3:
        return "handwriting"
    if family_kind == 4:
        return "display"
    if family_kind == 5:
        return "display"
    if family_kind == 2:
        # serif vs sans by bSerifStyle (11=Normal Sans, 12=Obtuse Sans, 13=Perp Sans, 14=Flared, 15=Rounded)
        if serif_style in (11, 12, 13, 14, 15):
            return "sans"
        if serif_style in (0, 1):
            return None
        return "serif"
    return None


def read_face(font, source_path: Path, face_index: int | None) -> dict[str, str]:
    """Extract one face's metadata into a row dict."""
    family = ""
    style = ""
    try:
        name_table = font["name"]
        # Prefer Windows Unicode (3,1), fall back to Mac Roman (1,0)
        def _get(nameID: int) -> str:
            for plat, enc in [(3, 1), (1, 0), (0, 3)]:
                rec = name_table.getName(nameID, plat, enc)
                if rec:
                    try:
                        return rec.toUnicode()
                    except Exception:
                        try:
                            return rec.string.decode("utf-16-be", errors="ignore")
                        except Exception:
                            return ""
            return ""
        family = _get(16) or _get(1)  # preferred family / family
        style = _get(17) or _get(2)
    except Exception:
        pass

    if not family:
        family = source_path.stem

    # script
    script = "latin"
    try:
        cmap = font.getBestCmap()
        script = guess_script_from_cmap(set(cmap.keys()))
    except Exception:
        pass

    # category
    category = None
    try:
        os2 = font["OS/2"]
        if hasattr(os2, "panose"):
            category = category_from_panose(os2.panose)
    except Exception:
        pass
    if not category:
        category = guess_category_from_name(f"{family} {style} {source_path.name}")

    weight = guess_weight_from_name(f"{family} {style}")

    try:
        rel = source_path.relative_to(FONTS_ROOT)
        vendor_folder = rel.parts[0] if rel.parts else ""
    except ValueError:
        vendor_folder = ""

    path_str = str(source_path)
    if face_index is not None:
        path_str = f"{path_str}#{face_index}"

    return {
        "path": path_str,
        "family": family,
        "style": style,
        "vendor_folder": vendor_folder,
        "script": script,
        "category_guess": category,
        "weight_guess": weight,
        "tags": "",
    }


def read_file_rows(file_path: Path) -> list[dict[str, str]]:
    from fontTools.ttLib import TTFont, TTCollection

    rows: list[dict[str, str]] = []
    suffix = file_path.suffix.lower()
    try:
        if suffix == ".ttc":
            col = TTCollection(str(file_path), lazy=True)
            for i, font in enumerate(col.fonts):
                try:
                    rows.append(read_face(font, file_path, i))
                except Exception:
                    rows.append(fallback_row(file_path, face_index=i))
        else:
            font = TTFont(str(file_path), lazy=True, fontNumber=0)
            rows.append(read_face(font, file_path, None))
    except Exception:
        rows.append(fallback_row(file_path, face_index=None))
    return rows


def fallback_row(file_path: Path, face_index: int | None) -> dict[str, str]:
    try:
        rel = file_path.relative_to(FONTS_ROOT)
        vendor_folder = rel.parts[0] if rel.parts else ""
    except ValueError:
        vendor_folder = ""
    name = file_path.stem
    path_str = str(file_path)
    if face_index is not None:
        path_str = f"{path_str}#{face_index}"
    return {
        "path": path_str,
        "family": name,
        "style": "",
        "vendor_folder": vendor_folder,
        "script": "latin",
        "category_guess": guess_category_from_name(name),
        "weight_guess": guess_weight_from_name(name),
        "tags": "",
    }


def load_existing_rows() -> list[dict[str, str]]:
    if not CSV_PATH.exists():
        return []
    with CSV_PATH.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return [dict(r) for r in reader]


def write_rows(rows: list[dict[str, str]]) -> None:
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    rows_sorted = sorted(rows, key=lambda r: (r.get("vendor_folder", ""), r.get("family", ""), r.get("path", "")))
    with CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for r in rows_sorted:
            writer.writerow({k: r.get(k, "") for k in COLUMNS})


def file_path_from_pathcol(path_value: str) -> str:
    """Strip `#<face_index>` from a `path` column value to get the actual file path."""
    if "#" in path_value:
        return path_value.rsplit("#", 1)[0]
    return path_value


def run_full() -> None:
    ensure_fonttools()
    if not FONTS_ROOT.exists():
        print(f"[font-pick] FONTS_ROOT not found: {FONTS_ROOT}", file=sys.stderr)
        sys.exit(1)
    files = list_font_files(FONTS_ROOT)
    print(f"[font-pick] scanning {len(files)} files...", file=sys.stderr)
    rows: list[dict[str, str]] = []
    for i, f in enumerate(files, 1):
        rows.extend(read_file_rows(f))
        if i % 200 == 0:
            print(f"  [{i}/{len(files)}]", file=sys.stderr)
    write_rows(rows)
    print(f"[font-pick] wrote {len(rows)} rows to {CSV_PATH}")


def run_sync(check_only: bool = False) -> None:
    if not CSV_PATH.exists():
        if check_only:
            print("[font-pick] no catalog yet; run --full first")
            return
        run_full()
        return
    existing = load_existing_rows()
    existing_files = {file_path_from_pathcol(r["path"]) for r in existing}
    current_files = {str(p) for p in list_font_files(FONTS_ROOT)}

    added_files = current_files - existing_files
    removed_files = existing_files - current_files

    if not added_files and not removed_files:
        if check_only:
            print("[font-pick] catalog up to date")
        # silent on no-op for skill startup speed
        return

    if check_only:
        print(f"[font-pick] would add {len(added_files)} files, remove {len(removed_files)} files")
        return

    ensure_fonttools()
    # Drop rows for removed files (all faces of those files).
    kept = [r for r in existing if file_path_from_pathcol(r["path"]) not in removed_files]

    # Read newly added files.
    new_rows: list[dict[str, str]] = []
    for f in sorted(added_files):
        new_rows.extend(read_file_rows(Path(f)))

    write_rows(kept + new_rows)

    # Count actual row deltas (faces, not just files).
    removed_face_count = len(existing) - len(kept)
    print(
        f"[font-pick] sync done: +{len(new_rows)} faces (from {len(added_files)} files), -{removed_face_count} faces (from {len(removed_files)} files)"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--full", action="store_true", help="rebuild catalog from scratch")
    group.add_argument("--sync", action="store_true", help="incremental sync (default)")
    group.add_argument("--check-only", action="store_true", help="print diff counts only")
    args = parser.parse_args()

    if args.full:
        run_full()
    elif args.check_only:
        run_sync(check_only=True)
    else:
        run_sync(check_only=False)


if __name__ == "__main__":
    main()
