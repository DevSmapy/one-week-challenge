"""Run with uv run --with mistune==3.4.0 python scripts/build_review.py."""

from pathlib import Path
from html import escape

import mistune

docs = Path(__file__).resolve().parents[1] / "docs"
issue = docs / "issues/vol-01"
source = (issue / "README.md").read_text(encoding="utf-8")
masthead, article = source.split("\n\n", 1)
name, details = masthead.split(" · ", 1)
heading, article = article.split("\n", 1)
title = heading.removeprefix("# ")
headline = " ".join(
    f"<span>{escape(part)}</span>" for part in title.replace(". ", ".\n").splitlines()
)
markdown = mistune.create_markdown(plugins=["table"])
intro, *sections = article.split("\n## ")
repo = "https://github.com/DevSmapy/one-week-challenge/blob/main/"


def render(text):
    return markdown(text).replace('src="assets/', 'src="issues/vol-01/assets/').replace(
        'href="../../../challenges/', f'href="{repo}challenges/'
    )


page = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | The OWC Review</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header>
<div>{escape(name.strip('*'))}</div>
<span>{escape(details)}</span>
</header>
<main>
<article>
<div class="lead">
<h1>{headline}</h1>
{render(intro)}</div>
"""
for section in sections:
    page += "<section>\n" + render("## " + section) + "</section>\n"
page += """</article>
</main>
<footer><a href="https://github.com/DevSmapy/one-week-challenge">One Week Challenge ↗</a></footer>
</body>
</html>
"""
(docs / "index.html").write_text(page, encoding="utf-8")
