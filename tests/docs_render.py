"""D12: a tiny Markdown-to-HTML converter for the one-page checklist (headings, task lists, bullets, bold, code, links), with print CSS for one Letter page."""
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = """@page{size:Letter;margin:.5in}
body{font:12.5px/1.4 -apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:#111;max-width:7.5in;margin:0 auto;padding:.3in}
h1{font-size:22px;margin:0 0 4px}h2{font-size:14px;margin:12px 0 4px;border-bottom:1px solid #bbb;padding-bottom:2px}
p{margin:0 0 6px}ul{list-style:none;margin:0;padding:0}li{margin:0 0 3px;padding-left:20px;position:relative}
li.task::before{content:"\\2610";position:absolute;left:0;font-size:15px;line-height:1}
code{font:11.5px Consolas,monospace;background:#f1f1f4;padding:0 3px}
@media print{body{padding:0}}"""


def inline(t):
    t = html.escape(t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    return t


def render(md):
    out, in_list = [], False
    for line in md.splitlines():
        if line.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            body = line[2:]
            task = body.startswith("[ ] ")
            out.append(f"<li class=\"{'task' if task else ''}\">{inline(body[4:] if task else body)}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if line.startswith("# "):
            out.append(f"<h1>{inline(line[2:])}</h1>")
        elif line.startswith("## "):
            out.append(f"<h2>{inline(line[3:])}</h2>")
        elif line.strip():
            out.append(f"<p>{inline(line)}</p>")
    if in_list:
        out.append("</ul>")
    title = html.escape(re.match(r"# (.*)", md).group(1))
    return f"<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>{title}</title><style>{CSS}</style></head><body>\n" + "\n".join(out) + "\n</body></html>\n"


if __name__ == "__main__":
    src = ROOT / "docs" / "morning-checklist.md"
    (ROOT / "docs" / "morning-checklist.html").write_text(render(src.read_text(encoding="utf-8")), encoding="utf-8", newline="")
    print("wrote docs/morning-checklist.html")
