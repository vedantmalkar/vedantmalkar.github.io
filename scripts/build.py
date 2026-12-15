from datetime import datetime
from html import escape
from pathlib import Path
import re
import shutil
import json
from blogs import build_blogs

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "_site"
FILENAME = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{2})_(\d{1,2})[:\-](\d{2})_(am|pm)\.txt", re.I)
NOTEBOOK_LIST = re.compile(r'(<ul\b[^>]*\bclass="notebook-entries"[^>]*>).*?(</ul>)', re.S)


def read_entries(root):
    entries = []
    for path in (root / "notebook").glob("*.txt"):
        match = FILENAME.fullmatch(path.name)
        if not match:
            raise ValueError(f"{path.name}: use day.month.year_hour:minute_am.txt (or pm)")
        day, month, year, hour, minute, period = match.groups()
        if not 1 <= int(hour) <= 12:
            raise ValueError(f"{path.name}: hour must be between 1 and 12")
        hour24 = int(hour) % 12 + (12 if period.lower() == "pm" else 0)
        try:
            date = datetime(2000 + int(year), int(month), int(day), hour24, int(minute))
        except ValueError as error:
            raise ValueError(f"{path.name}: {error}") from error
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            raise ValueError(f"{path.name}: write a thought before publishing it")
        entries.append((date, text, path.name))
    entries.sort(reverse=True)
    dates = [date for date, _, _ in entries]
    if len(dates) != len(set(dates)):
        raise ValueError("Two notebook files have the same date and time; give them distinct times")
    return entries


def build(root=ROOT, output=OUTPUT):
    entries = read_entries(root)
    homepage = (root / "index.html").read_text(encoding="utf-8")
    if len(NOTEBOOK_LIST.findall(homepage)) != 1:
        raise ValueError('index.html must contain one <ul class="notebook-entries"> list')
    template = (root / "scripts" / "thought.html").read_text(encoding="utf-8")
    theme_file = root / "notebook" / "themes.json"
    themes = json.loads(theme_file.read_text(encoding="utf-8")) if theme_file.exists() else {}
    pages = []
    links = []
    for date, text, source_name in entries:
        label = f"{date.day}.{date.month}.{date:%y}  {date.hour % 12 or 12}:{date:%M} {'am' if date.hour < 12 else 'pm'}"
        filename = f"{date:%Y-%m-%d-%H%M}.html"
        paragraphs = re.split(r"\n\s*\n", text)
        body = "\n".join(f"      <p>{escape(paragraph)}</p>" for paragraph in paragraphs)
        theme = themes.get(source_name, "")
        if theme not in {"", "doom", "sunrise"}:
            raise ValueError(f"{source_name}: unknown notebook theme {theme!r}")
        theme_styles = f'<link rel="stylesheet" href="assets/{theme}.css">' if theme else ""
        backdrop = ""
        if theme == "doom":
            theme_styles += '\n  <script src="assets/doom-player.js" defer></script>'
            backdrop = '<div class="doom-backdrop" aria-hidden="true"><div class="doom-mask"></div></div>'
        elif theme == "sunrise":
            backdrop = '<div class="sunrise-backdrop" aria-hidden="true"><div class="sunrise-sun"></div><div class="sunrise-horizon"></div></div>'
        values = {
            "DATE": date.isoformat(timespec="minutes"),
            "LABEL": label,
            "BODY": body,
            "THEME_ATTR": f' class="{theme}"' if theme else "",
            "THEME_STYLES": theme_styles,
            "BACKDROP": backdrop,
        }
        page = re.sub(r"\{\{(DATE|LABEL|BODY|THEME_ATTR|THEME_STYLES|BACKDROP)\}\}", lambda match: values[match[1]], template)
        pages.append((filename, page))
        music = ' data-doom-entry' if theme == "doom" else ""
        links.append(f'      <li><a href="notebook/{filename}"{music}><time datetime="{date.isoformat(timespec="minutes")}">{label}</time></a></li>')
    if not links:
        links.append('      <li class="item-desc">nothing here yet.</li>')
    homepage = NOTEBOOK_LIST.sub(
        lambda match: match[1] + "\n" + "\n".join(links) + "\n    " + match[2],
        homepage,
    )
    if any('data-doom-entry' in link for link in links):
        homepage = homepage.replace('</body>', '<script src="notebook/assets/doom-player.js" defer></script>\n</body>')

    output.mkdir(parents=True, exist_ok=True)
    notebook = output / "notebook"
    notebook.mkdir(exist_ok=True)
    for stale in notebook.glob("*.html"):
        stale.unlink()
    for source in root.iterdir():
        if source.is_file() and (source.suffix.lower() in {".html", ".css", ".js", ".gif", ".jpg", ".jpeg", ".png", ".webp", ".svg", ".ico"} or source.name == "CNAME"):
            shutil.copy2(source, output / source.name)
    shutil.copy2(root / "notebook" / "style.css", notebook / "style.css")
    assets = root / "notebook" / "assets"
    if assets.exists():
        shutil.copytree(assets, notebook / "assets", dirs_exist_ok=True)
    for filename, page in pages:
        (notebook / filename).write_text(page, encoding="utf-8")
    homepage = build_blogs(root, output, homepage)
    (output / "index.html").write_text(homepage, encoding="utf-8")
    (output / ".nojekyll").touch()
    return len(entries)


if __name__ == "__main__":
    try:
        print(f"Built {build()} notebook entries in {OUTPUT}")
    except ValueError as error:
        raise SystemExit(str(error))
