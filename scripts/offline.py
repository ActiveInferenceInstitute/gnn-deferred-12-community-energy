"""Create a script-free, portable edition without modifying Template's sealed HTML."""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "output/web"
REPORTS = ROOT / "output/reports"
PAPER = ROOT / "docs/manuscript"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mathml(m: re.Match[str]) -> str:
    kind, contents = m.groups()
    s = html.unescape(contents).strip()
    if (s[:2], s[-2:]) not in {("\\(", "\\)"), ("\\[", "\\]")}:
        raise ValueError(f"Unrecognized math wrapper: {s[:50]}")
    delim = "$$" if kind == "display" else "$"
    item = delim + s[2:-2].strip() + delim
    p = subprocess.run(
        ["pandoc", "-f", "markdown+tex_math_dollars", "-t", "html5", "--mathml", "--wrap=none"],
        input=item,
        text=True,
        check=True,
        capture_output=True,
    )
    v = p.stdout.strip().removeprefix("<p>").removesuffix("</p>")
    if "<math" not in v:
        raise ValueError(f"Failed to convert math: {p.stderr[:300]}")
    return v


class Audit(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.figures = 0
        self.labels: set[str] = set()
        self.links: set[str] = set()
        self.maths = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in {"script", "iframe", "link", "object", "embed"}:
            raise ValueError(f"External element {tag}")
        if "src" in a and not a["src"].startswith("data:image/"):
            raise ValueError(f"Unembedded {tag}")
        if tag == "img":
            if not a.get("alt"):
                raise ValueError("Missing illustration description")
            self.figures += 1
        if "id" in a:
            if a["id"] in self.labels:
                raise ValueError(f"Duplicate ID {a['id']}")
            self.labels.add(a["id"])
        if tag == "math":
            self.maths += 1
        if tag == "a" and a.get("href"):
            href = a["href"]
            if href.startswith("#"):
                self.links.add(href[1:])
            elif not href.startswith(("https://", "http://", "mailto:", "doi:")):
                raise ValueError(f"Nonportable link {href}")


def page_count(pdf: Path) -> int:
    if shutil.which("pdfinfo"):
        info = subprocess.check_output(["pdfinfo", str(pdf)], text=True)
        match = re.search(r"^Pages:\s+(\d+)", info, re.M)
        if match:
            return int(match.group(1))
    pages = len(re.findall(rb"/Type\s*/Page\b", pdf.read_bytes()))
    if pages < 1:
        raise ValueError("Could not determine PDF page count")
    return pages


def create() -> None:
    source = WEB / "index.html"
    body = source.read_text(encoding="utf-8")
    body = re.sub(r"<script\b.*?</script>|<link\b[^>]*>", "", body, flags=re.S | re.I)
    body = re.sub(
        r'<a class="figure-full-size-link"[^>]*>(<img\b.*?/>)<span[^>]*>.*?</span></a>',
        r"\1",
        body,
        flags=re.S,
    )

    def png(m):
        src = (WEB / html.unescape(m[1])).resolve()
        if not src.is_relative_to(ROOT / "output") or src.suffix != ".png":
            raise ValueError(src.name)
        return 'src="data:image/png;base64,' + base64.b64encode(src.read_bytes()).decode() + '"'

    body = re.sub(r'src="([^"]+)"', png, body)
    body = re.sub(r'<span\s+class="math (inline|display)">(.*?)</span>', mathml, body, flags=re.S)
    body = body.replace(
        "</head>",
        """<style>
    body {max-width: 54rem; margin:auto; padding:clamp(1rem,4vw,3rem); line-height:1.6}
    .paper-frontmatter-page,figure{break-inside:avoid}
    #paper-frontmatter{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,22rem),1fr));gap:2rem;}
    #paper-frontmatter h1 {font-size:1.12rem; min-height:3em}
    #paper-frontmatter figure {margin:0}
    figcaption {font-size:.94rem;line-height:1.45;margin:.7rem 0}
    math[display=block],pre,table{max-width:100%;overflow:auto}table{display:block}
    .paper-cover img{width:100%} img {height:auto}
    .series{font:600 .8rem/1.5 system-ui;letter-spacing:.1em;color:#0a7164}
    :root{--ink:#102942;--teal:#00655e}
    body{color:var(--ink);background:#fff;font-family:Georgia,serif;font-size:1.12rem;line-height:1.65}
    h1,h2,h3{font-family:system-ui,sans-serif;letter-spacing:-.025em;line-height:1.22}
    h1:not(.title){margin-top:2.4rem;border-top:1px solid #c7d5dd;padding-top:1.2rem}
    h2{color:var(--teal)} a{color:var(--teal);text-underline-offset:.18em}
    img{max-width:100%} td,th{font: .93rem/1.4 system-ui;padding:.55rem}
    th{background:var(--ink);color:white}
    figcaption{color:#384e63;font-family:system-ui}
    pre{padding:1em;background:#eef4f4}code{overflow-wrap:anywhere}
    @media print {#paper-frontmatter{display:block}.paper-frontmatter-page{break-before:page}}
    </style></head>""",
    )
    import yaml

    cfg = yaml.safe_load((PAPER / "config.yaml").read_text(encoding="utf-8"))
    publication = json.loads((ROOT / "publication.json").read_text(encoding="utf-8"))
    author = cfg["authors"][0]
    name = html.escape(author["name"])
    contact = html.escape(author["email"])
    orcid = html.escape(author["orcid"])
    affiliation = html.escape(author["affiliation"])
    status = html.escape(
        publication.get("doi") or publication.get("doi_status") or "Unreleased research preprint - no DOI assigned"
    )
    byline = '<p class="author">Daniel Ari Friedman</p>'
    if body.count(byline) != 1:
        raise ValueError("Unexpected byline structure")
    body = body.replace(
        byline,
        '<div class="author" style="font:1rem/1.4 system-ui;text-align:center;margin:.65rem auto">'
        f"<strong>{name}</strong> · {affiliation}<br>"
        f'<a href="mailto:{contact}">{contact}</a><br>'
        f'<a href="https://orcid.org/{orcid}">ORCID {orcid}</a> · {status}</div>'
        '<p class="series" style="text-align:center">RESEARCH PREPRINT &nbsp; / &nbsp; OFFLINE EDITION</p>',
    )
    pdf = ROOT / "output/pdf" / (ROOT.name + "_combined.pdf")
    printed = ""
    if shutil.which("pdftotext"):
        printed = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], text=True)
        cover = printed.split("\f")[0]
        for field in (author["name"], author["affiliation"], contact, orcid):
            if field not in cover:
                raise ValueError("Missing cover field " + field)
        if "[?]" in printed or "??" in printed or re.search(r"@(?:eq|def|prop|thm|lem|ex|fig|tbl):", printed):
            raise ValueError("Unresolved reference token in printed PDF")
    pages = page_count(pdf)
    source_text = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted(PAPER.glob("0*.md"))
    )
    for key in sorted(set(re.findall(r"\{#fig:([\w-]+)\}", source_text))):
        if not re.search(r"\[@fig:" + re.escape(key) + r"\]", source_text):
            raise ValueError(("Unreferenced figure", key))
    registry = json.loads((PAPER / "figures/figure_registry.json").read_text(encoding="utf-8"))
    for item in registry["figures"]:
        if not (PAPER / "figures" / item["filename"]).is_file():
            raise ValueError("Missing figure " + item["filename"])
        if not item.get("metadata", {}).get("alt_text", "").strip():
            raise ValueError("Missing figure alt " + item["label"])
    a = Audit()
    a.feed(body)
    missing = a.links - a.labels - {""}
    expected_figures = len(registry["figures"]) + 1
    if missing or a.figures != expected_figures or re.search(r'@import|url\(\s*["\x27]?https?://', body):
        raise ValueError((missing, a.figures, expected_figures))
    path = ROOT / "output/offline.html"
    path.write_text(body, encoding="utf-8")
    data = {
        "source_sha256": digest(source),
        "formal_blocks": {},
        "numbered_equations": {},
        "offline_sha256": digest(path),
        "figures": a.figures,
        "pages": pages,
        "mathml": a.maths,
        "internal_links": len(a.links),
        "contact": contact,
        "doi_status": publication.get("doi_status", "unreleased preprint; no DOI assigned"),
        "manuscript_doi": publication.get("doi", ""),
        "release_status": publication.get("release_status", "unreleased"),
        "figure_labels": [item["label"] for item in registry["figures"]],
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "pdf_sha256": digest(pdf),
        "evidence_manifest_sha256": digest(ROOT / "evidence/manifest.json"),
    }
    (REPORTS / "offline-edition.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print("Offline edition", data["offline_sha256"][:16], a.figures, "illustrations,", a.maths, "equations")


if __name__ == "__main__":
    create()
