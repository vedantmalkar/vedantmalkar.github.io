from datetime import date
from html import escape
import re
import shutil

import markdown


def build_blogs(root, output, homepage):
    posts = []
    for source in sorted((root / "blogs").glob("*.md"), reverse=True):
        match = re.fullmatch(r"(\d{4}-\d{2}-\d{2})-([a-z0-9-]+)", source.stem)
        if not match:
            raise ValueError(f"{source.name}: use YYYY-MM-DD-title.md for blog filenames")
        published = date.fromisoformat(match[1])
        text = source.read_text(encoding="utf-8").strip()
        heading, _, body = text.partition("\n")
        if not heading.startswith("# ") or not body.strip():
            raise ValueError(f"{source.name}: start with a # title followed by your article")
        title = heading[2:].strip()
        posts.append((published, source.stem + ".html", title, body))

    folder = output / "blogs"
    folder.mkdir(exist_ok=True)
    for stale in folder.glob("*.html"):
        stale.unlink()
    links = []
    if posts:
        template = (root / "scripts" / "blog.html").read_text(encoding="utf-8")
        shutil.copy2(root / "blogs" / "style.css", folder / "style.css")
        assets = root / "blogs" / "assets"
        if assets.exists():
            shutil.copytree(assets, folder / "assets", dirs_exist_ok=True)
        for published, filename, title, body in posts:
            rendered = markdown.markdown(body, extensions=["fenced_code", "tables", "sane_lists"])
            values = {"TITLE": escape(title), "DATE": published.isoformat(), "LABEL": f"{published.day} {published:%B %Y}", "BODY": rendered}
            page = re.sub(r"\{\{(TITLE|DATE|LABEL|BODY)\}\}", lambda match: values[match[1]], template)
            (folder / filename).write_text(page, encoding="utf-8")
            category = "shakti" if "-shakti-" in filename else str(published.year)
            links.append(f'<li><span class="year">{category}</span><span><span class="item-title"><a href="blogs/{filename}">{escape(title)}</a></span></span></li>')
    pattern = re.compile(r'(<ul\b[^>]*\bid="writings-list"[^>]*>).*?(</ul>)', re.S)
    if len(pattern.findall(homepage)) != 1:
        raise ValueError('index.html must contain one <ul id="writings-list"> list')
    return pattern.sub(lambda match: match[1] + "\n" + "\n".join(links) + "\n    " + match[2], homepage)
