#!/usr/bin/env python3
"""Prepare Orozco Realty Webflow exports and check the exact files going to Pages."""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SITE = 'data-wf-site="691facbe35fbba00c096f2b7"'
MAIN_CSS = "css/orozcorealty.webflow.css"
MAIN_JS = "js/webflow.js"
CONTACT = "/utilities/contact-orozco-realty.html"
PCS = "/military/pcs-support.html"
GUIDANCE = "/buy/financial-guidance.html"
MILITARY = "/military/support.html"
VA = "/military/va-homebuying-guide.html"
INFO = "/utilities/information-page.html#Math-Formulas"
MORTGAGE = GUIDANCE + "#pcs1-compare"
# These four files are referenced by the export but Webflow omits the actual PNGs.
MILITARY_IMAGES = ["images/Military-New-Home.png"] + [
    f"images/bafab13b1bfb46db75565125747a8822_Property-Small-Image-7-p-{width}.png"
    for width in (500, 800, 1080)
]
ROUTES = {
    "/contact-us/contact-us": CONTACT,
    "/contact-orozco-realty": CONTACT,
    "/military/air-force": MILITARY,
    "/military/air-force-pcs-support": PCS,
    "/military/pcs-snapshot": PCS + "#pcs1-find",
    "/military/re-defined": "/military/home-search.html",
    "/buy/financial-support": MORTGAGE,
    "/mortgage-calculator": MORTGAGE,
    "/financial-guidance": "/military/financial-guidance.html",
    # The assistant on this page checks the extensionless GitHub Pages path.
    "/financial-analysis": "/military/financial-analysis",
    "/information-page#pi-math": INFO,
    "/information-page#pi-flow": INFO,
    "/va-command-center#tw-va-basics": VA + "#tw-va-basics",
    "/ask-elena": "/index.html#tor-meet-elena-link",
    "/market/laredo": "/properties.html#tor-laredo-zip-header",
    "/buy/san-antonio": "/idx.html#tor-featured-homes",
    "/blogs-and-more": "/properties.html",
    "/blogs/steps-to-home-buying": "/index.html#tl-buying",
    "https://orozcorealty.webflow.io/buy/home-page": GUIDANCE,
    "https://orozcorealty.webflow.io/sell/home-page": CONTACT,
    "https://orozcorealty.webflow.io/military/air-force": MILITARY,
    "https://orozcorealty.webflow.io/about-us": "/about-us.html",
}
FONTS = {
    ("Cormorant Garamond", "normal"): "cormorant-garamond-latin-400-normal",
    ("Cormorant Garamond", "italic"): "cormorant-garamond-latin-400-italic",
    ("Cinzel", "normal"): "cinzel-latin-500-normal",
}


def fix_css(text):
    def font(match):
        block = match[0]
        family = re.search(r"font-family:\s*['\"]?([\w ]+)", block)
        style = re.search(r"font-style:\s*(\w+)", block)
        name = FONTS.get((family[1], style[1])) if family and style else None
        if name:
            block = re.sub(r"""url\(['"]\.\./images/['"]\)\s*format\(['"]truetype['"]\)""",
                           f"url('../site-assets/fonts/{name}.woff2') format('woff2')", block)
        return block

    text = re.sub(r"@font-face\s*\{[^}]*\}", font, text)
    # A desktop breakpoint removes all spacing between Contact Us and the primary link.
    text = text.replace(".torfh-hero-actions {\n    grid-column-gap: 0vw;",
                        ".torfh-hero-actions {\n    grid-column-gap: 2.25vw;")
    return text.replace("background-image: url('../images/');", "background-image: none;")


def fix_hero(text):
    # The three primary actions are already links. Remove the conflicting inner
    # listeners from this version of the embed without touching Buyer’s Brief.
    # Match the known embed exactly so later Designer edits aren't swallowed.
    brief = """function brief(ev){
 const source=document.querySelector('[data-tor-buyers-brief="open"]'),panel=document.querySelector('#tor-buyers-brief');
 const back=ev.currentTarget;
 if(!source||!panel?.dataset.attached){location.assign('/buy/financial-guidance');return}
 source.click();
 if(panel.open)panel.addEventListener('close',()=>back.focus({preventScroll:true}),{once:true})
}
"""
    routes = """function route(n,url){
 if(!n)return;n.setAttribute('role','link');n.tabIndex=0;
 n.addEventListener('click',()=>location.assign(url));
 n.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();n.click()}})
}
route(copies[0].querySelector('.fhx-btn'),'/military/home-search');
route(copies[2].querySelector('.fhx-btn'),'/military/support');
for(const n of [copies[0].querySelector('.fhx-link'),copies[1].querySelector('.fhx-btn')]){
 action(n,brief);n.setAttribute('aria-haspopup','dialog');n.setAttribute('aria-controls','tor-buyers-brief')
}
"""
    if "route(copies[0].querySelector('.fhx-btn'),'/military/home-search');" in text:
        if routes not in text or brief not in text:
            raise ValueError("Hero JavaScript changed. Review its destinations before importing.")
        text = text.replace(brief, "", 1).replace(routes, "", 1)
    text = text.replace("[$('.elena'),copies[1].querySelector('.fhx-link'),copies[2].querySelector('.fhx-link')]",
                        "[$('.elena'),copies[2].querySelector('.fhx-link')]")
    # Only the controls actually labelled Contact Us become anchors.
    return re.sub(r'<div data-fh="link" class="torfh-secondary">(\s*<div [^>]*>Contact Us</div>\s*'
                  r'<div [^>]*>[^<]*</div>\s*)</div>',
                  rf'<a href="{CONTACT}" data-fh="link" class="torfh-secondary">\1</a>', text)


def fix_html(name, text, aliases, versions):
    if name == "index.html":
        text = fix_hero(text)
        for key, label in (("privacy-policy", "Privacy"), ("terms-conditions", "Terms")):
            text = text.replace(f'href="/{key}" class="tor-footer-link">{label}</a>',
                                f'href="{CONTACT}" class="tor-footer-link">{label} questions</a>')
        text = text.replace("location.assign('/military/air-force')", f"location.assign('{MILITARY}')")
    if name == "idx.html":
        text = text.replace('<section data-tor-featured="homes"',
                            '<section id="tor-featured-homes" data-tor-featured="homes"')
    if name == "military/support.html":
        text = text.replace("base:'/military/air-force-pcs-support'", f"base:'{PCS}'")
        text = text.replace("'.home-text','/blogs-and-more'", "'.home-text','/properties.html'")
        text = text.replace('href="#" class="pcsj-primary-link">Explore PCS Resources',
                            f'href="{PCS}" class="pcsj-primary-link">Explore PCS Resources')
    if name == "military/financial-guidance.html":
        text = text.replace("a.setAttribute('href','/contact-orozco-realty')",
                            f"a.setAttribute('href','{CONTACT}')")
    # Preserve fragments on the old PCS links, with a separate destination for
    # Base Demographics (the old #pcs1-find fragment is the snapshot).
    text = text.replace('href="/military/air-force-pcs-support#pcs1-find" class="tor-footer-link">Base demographics',
                        f'href="{PCS}#pcs1-compare" class="tor-footer-link">Base demographics')
    text = text.replace('href="/military/air-force-pcs-support" class="footer-link-11">Base Demo',
                        f'href="{PCS}#pcs1-compare" class="footer-link-11">Base Demo')

    def anchor(match):
        href = match[2]
        path, _, fragment = href.partition("#")
        dest = ROUTES.get(href, href)
        if path == "/military/air-force-pcs-support" and fragment:
            dest = PCS + "#" + fragment
        return match[1] + dest + '"'

    text = re.sub(r'(<a\b[^<>]*?\bhref=")([^"]*)"', anchor, text)
    for original, replacement in aliases.items():
        text = text.replace(original, replacement)
    for error, correction in {
        "TECHNOLLGY": "TECHNOLOGY",
        "know befor you buy.": "Know before you buy.",
        "HomeOwnership": "Homeownership",
        "automaically": "automatically",
        "Your dates. Your decisions.": "Your data. Your decisions.",
        "Solutions that works": "Solutions that work",
        "Homeownershiop": "Homeownership",
        "Business Analytst": "Business Analyst",
        "San AnTonio": "San Antonio",
    }.items():
        text = text.replace(error, correction)

    # Keep Webflow's relative paths, including ../ on nested pages.
    def version(match):
        path = match[2]
        key = urljoin("/" + name, path).lstrip("/")
        if key not in versions:
            return match[0]
        return match[1] + path + "?v=" + versions[key] + '"'

    return re.sub(r'((?:href|src)=")([^"?#:]+\.(?:css|js))(?:\?v=[\w.-]+)?"', version, text)


class References(HTMLParser):
    """Collect actual URLs rather than matching JS strings that contain markup."""
    def __init__(self, name, files, errors, recover=None):
        super().__init__()
        self.name = name
        self.files = files
        self.errors = errors
        self.recover = recover
        self.ids = set()
        self.targets = set()
        self.in_style = False
        self.contact_links = 0

    def check(self, raw):
        if not raw or raw.startswith(("#", "data:", "blob:", "javascript:", "tel:", "mailto:")):
            return
        parsed = urlsplit(urljoin("https://theorozcorealty.com/" + self.name, raw))
        if parsed.hostname not in {"www.theorozcorealty.com", "theorozcorealty.com"}:
            return
        path = unquote(parsed.path).lstrip("/")
        if not path or path.endswith("/"):
            path += "index.html"
        if path not in self.files and path + ".html" in self.files:
            path += ".html"
        if path not in self.files:
            if self.recover is not None and self.recover(path):
                return
            self.errors.add(f"{self.name} line {self.getpos()[0]} refers to missing {raw}")
        elif parsed.fragment and path.endswith(".html"):
            self.targets.add((path, unquote(parsed.fragment)))

    def css(self, text):
        for ref in re.findall(r"""url\(\s*['"]?([^'")]+)""", text):
            self.check(ref.strip())

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        if tag == "style":
            self.in_style = True
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        for field in ("href", "src", "poster", "data-poster-url"):
            self.check(attrs.get(field))
        for url in (attrs.get("data-video-urls") or "").split(","):
            self.check(url.strip())
        srcset = attrs.get("srcset") or ""
        if not srcset.startswith("data:"):
            for item in srcset.split(","):
                self.check(re.sub(r"\s+[\d.]+[wx]$", "", item.strip()))
        self.css(attrs.get("style") or "")
        if tag == "a" and "torfh-secondary" in attrs.get("class", "").split() and attrs.get("href") == CONTACT:
            self.contact_links += 1

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False

    def handle_data(self, text):
        if self.in_style:
            self.css(text)


def process(root, check=False):
    root = root.resolve()
    files = set()
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "node_modules"]
        for filename in names:
            file = Path(folder) / filename
            if not file.is_symlink() and not filename.startswith("."):
                files.add(file.relative_to(root).as_posix())
    errors = set()
    changes = {}
    # A manual Webflow copy often replaces images/ but omits previously exported
    # responsive variants. Restore only referenced, tracked assets from HEAD.
    # The staging/CI check still requires every asset to exist physically.
    tracked_assets = set()
    if not check:
        tracked_assets = set(subprocess.check_output(
            ["git", "ls-tree", "-r", "--name-only", "HEAD", "--", "images/", "fonts/", "videos/"],
            cwd=ROOT).decode().splitlines())

    def recover_asset(path):
        if (path not in tracked_assets or not path.startswith(("images/", "fonts/", "videos/"))
                or ".." in PurePosixPath(path).parts):
            return False
        changes[path] = subprocess.check_output(["git", "show", "HEAD:" + path], cwd=ROOT)
        files.add(path)
        return True

    for name in MILITARY_IMAGES:
        if name not in files and not check:
            # Recover only these known omissions after a manual images/ replacement.
            changes[name] = subprocess.check_output(["git", "show", "HEAD:" + name], cwd=ROOT)
            files.add(name)
    expected = {"index.html", MAIN_CSS, MAIN_JS, "CNAME", *MILITARY_IMAGES}
    missing = expected - files
    if missing:
        raise ValueError("Missing required files: " + ", ".join(sorted(missing)))
    if (root / "CNAME").read_text().strip() != "theorozcorealty.com":
        raise ValueError("Check the custom domain in CNAME.")
    aliases = {f.replace(" ", "-"): quote(f) for f in files
               if f.startswith("images/") and " " in f and f.replace(" ", "-") not in files}
    parsers = {}
    versions = {}
    for name in sorted(files):
        if not name.startswith(("css/", "js/")) or not name.endswith((".css", ".js")):
            continue
        data = (root / name).read_bytes()
        if name.endswith(".css"):
            css = fix_css(data.decode()) if name == MAIN_CSS else data.decode()
            if data != css.encode():
                changes[name] = data = css.encode()
            References(name, files, errors, recover_asset if not check else None).css(css)
        versions[name] = hashlib.sha256(data).hexdigest()[:12]
    for name in sorted(f for f in files if f.endswith(".html")):
        data = (root / name).read_bytes()
        html = fix_html(name, data.decode(), aliases, versions)
        if data != html.encode():
            changes[name] = html.encode()
        parser = parsers[name] = References(name, files, errors, recover_asset if not check else None)
        parser.feed(html)
        parser.close()
        if name == "index.html" and 'class="torfh-hero"' in html:
            if parser.contact_links != 2 or "action(n,brief)" in html:
                errors.add("Check both homepage Contact Us links and hero handlers.")
    for page, parser in parsers.items():
        for dest, fragment in parser.targets:
            if fragment not in parsers[dest].ids:
                errors.add(f"{page} refers to missing {dest}#{fragment}")
    if check and changes:
        errors.add("Files need preparation: " + ", ".join(sorted(changes)))
    if errors:
        raise ValueError("\n".join(sorted(errors)))
    for name, data in changes.items():
        path = root / name
        if path.is_symlink() or root not in path.resolve().parents:
            raise ValueError(f"Unexpected link at {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print(f"Checked {len(parsers)} pages and {len(versions)} CSS/JS files. "
          f"Prepared {len(changes)} files. No missing local references found.")
    return set(changes)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def staged_copy(directory):
    git("checkout-index", "--all", "--prefix=" + str(directory) + os.sep)


def import_zip(path, directory):
    """Overlay just Webflow files in a scratch copy. Validate before writing."""
    if git("status", "--porcelain", "-uno"):
        raise ValueError("Import would overlay tracked changes. Use 'prepare' for an export already copied in.")
    staged_copy(directory)
    selected = set()
    with zipfile.ZipFile(path) as archive:
        for entry in archive.infolist():
            name = entry.filename
            if entry.is_dir():
                continue
            parts = PurePosixPath(name).parts
            if not parts or any(p.startswith(".") for p in parts) or "\\" in name or name.startswith("/"):
                raise ValueError(f"Unexpected path in archive: {name}")
            page = name.endswith(".html") and parts[0] not in {"netlify", "scripts", "site-assets", "node_modules"}
            if not (page or parts[0] in {"css", "js", "images", "fonts", "videos"}):
                raise ValueError(f"Unexpected file in archive: {name}")
            if name in selected or PurePosixPath(name).as_posix() != name:
                raise ValueError(f"Duplicate or irregular filename: {name}")
            selected.add(name)
            out = directory / name
            if directory not in out.resolve().parents or out.is_symlink():
                raise ValueError(f"Unexpected path in archive: {name}")
            out.parent.mkdir(parents=True, exist_ok=True)
            data = archive.read(entry)
            if page and SITE.encode() not in data:
                raise ValueError(f"Wrong Webflow site in {name}")
            out.write_bytes(data)
    if not {"index.html", MAIN_CSS, MAIN_JS} <= selected or SITE not in (directory / "index.html").read_text():
        raise ValueError("Expected the Orozco Realty Webflow ZIP with index.html at its root.")
    selected.update(process(directory))
    tracked = set(git("ls-files", "-z").decode().split("\0"))
    for name in selected:
        dest = ROOT / name
        if ROOT not in dest.resolve().parents or dest.is_symlink() or (dest.exists() and name not in tracked):
            raise ValueError(f"Will not overwrite an untracked file or link: {name}")
    for name in sorted(selected):
        src, dest = directory / name, ROOT / name
        if not dest.exists() or src.read_bytes() != dest.read_bytes():
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(src.read_bytes())
    print("Export imported. Review git status and git diff before committing. No files were deleted.")


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("command", choices=("import", "prepare", "check", "staged"))
    args.add_argument("archive", nargs="?", type=Path)
    opts = args.parse_args()
    if opts.command == "import" and not opts.archive:
        args.error("Pass the downloaded .zip file after 'import'.")
    if opts.command in {"prepare", "check"}:
        process(ROOT, check=opts.command == "check")
        return
    with tempfile.TemporaryDirectory(prefix="tor-webflow-") as tmp:
        directory = Path(tmp).resolve()
        if opts.command == "import":
            import_zip(opts.archive.expanduser(), directory)
        else:
            staged_copy(directory)
            process(directory, check=True)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        sys.exit(f"Webflow validation failed.\n{exc}")
