"""The printed worksheet for a lesson article: one A4 PDF per level in static/worksheets/, with the
answer key alone on the last page. Run it after changing the article or its exercises, then build.

    python3 tools/worksheet.py would-you-miss-work-to-play-a-video-game

It needs Google Chrome, which does the printing."""
import hashlib, html, json, re, subprocess, sys, tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "static" / "worksheets"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
if len(sys.argv) != 2:
    raise SystemExit("usage: python3 tools/worksheet.py <article-slug>")
SLUG = sys.argv[1]
MD = next((REPO / "content").glob("*-" + SLUG + ".md"))
EX = json.loads((REPO / "content" / "exercises" / (SLUG + ".json")).read_text())
LEVELS = ["Core", "Intermediate", "Advanced"]
CEFR = {"Core": "B1", "Intermediate": "B2", "Advanced": "C1/C2"}
esc = html.escape

raw = MD.read_text()
head, body = raw.split("\n---\n", 1)
meta = dict(l.split(": ", 1) for l in head.split("\n") if ": " in l)
parts = re.split(r"^=== (.+?) ===\s*$", body, flags=re.M)
sec = {parts[i].strip(): parts[i + 1].strip() for i in range(1, len(parts), 2)}


def level_text(level):
    lines = sec[level].split("\n")
    own = {}
    while lines and re.match(r"^(title|summary|audio|voice): ", lines[0]):
        k, v = lines.pop(0).split(": ", 1)
        own[k] = v
    paras = [p.strip() for p in "\n".join(lines).split("\n\n") if p.strip()]
    return own.get("title", meta["title"]), own.get("summary", meta["summary"]), paras


def bullets(name):
    return [re.sub(r"^[-\d.\s]+", "", l).strip() for l in sec.get(name, "").split("\n") if l.strip()]


def order(seed, n):
    return sorted(range(n), key=lambda i: hashlib.md5("{}|{}".format(seed, i).encode()).hexdigest())


def gap(s, cls="gap"):
    a, b = s.split("____", 1)
    return '{}<span class="{}"></span>{}'.format(esc(a), cls, esc(b))


def task(n, title, how, inner, extra=""):
    return ('<section class="task {x}"><h3><span class="num">{n}</span>{t}</h3>'
            '<p class="how">{h}</p>{i}</section>').format(x=extra, n=n, t=esc(title), h=how, i=inner)


def sheet(level, teacher, size=""):
    key = level.lower()
    d = EX["levels"][key]
    title, summary, paras = level_text(level)
    taken = {x.lower() for i in d["grammar"]["items"] for x in i["a"].split("|")} | {i["a"].lower() for i in d["gap"]["items"]}
    words = [w for w in d["pre"] + d["match"] if w["t"].lower() not in taken][:8]  # a key word must not give away a later answer
    od = order(SLUG + key, len(words))
    letter = {i: chr(65 + pos) for pos, i in enumerate(od)}
    ans = []

    # 1 warm-up
    warm = "<ol class='qs'>{}</ol>".format("".join("<li>{}</li>".format(esc(q)) for q in bullets(level + " before you read")))
    t1 = task(1, "Warm up", "Talk about these questions with a partner.", warm)

    # 2 key words
    left = "".join('<li><span class="box"></span><b>{}</b></li>'.format(esc(w["t"])) for w in words)
    right = "".join('<li><b>{}</b>{}</li>'.format(chr(65 + n), esc(words[i]["d"])) for n, i in enumerate(od))
    t2 = task(2, "Key words",
              "These words are in the article. Write the letter of the meaning (A to {}) in each box.".format(chr(64 + len(words))),
              '<div class="kw"><ol class="kw-w">{}</ol><ul class="kw-m">{}</ul></div>'.format(left, right))
    ans.append(("2 Key words", ["{} {}".format(n, letter[i]) for n, i in enumerate(range(len(words)), 1)]))

    # 3 the article
    art = "".join('<p><span class="pn">{}</span>{}</p>'.format(n, esc(p)) for n, p in enumerate(paras, 1))
    src = []
    for k in ("source", "source-2", "source-3"):
        if meta.get(k):
            src.append(esc(meta[k].split("|")[0].strip()))
    t3 = ('<section class="task read"><h3><span class="num">3</span>Read the article</h3>'
          '<p class="how">Underline the key words from task 2. The paragraphs are numbered.</p>'
          '<div class="art"><p class="sum">{s}</p><div class="cols">{a}</div>'
          '<p class="src">Sources: {src}.{cr}</p></div></section>').format(
              s=esc(summary), a=art, src="; ".join(src), cr=" Picture: {}.".format(esc(meta["image-credit-label"])) if meta.get("image-credit-label") else "")

    # 4 understanding
    rows = "".join('<li><span class="st">{}</span><span class="tfn"><i>T</i><i>F</i><i>NG</i></span></li>'.format(esc(i["s"]))
                   for i in d["tfn"])
    t4 = task(4, "True, false or not given",
              "Circle <b>T</b> (true), <b>F</b> (false) or <b>NG</b> (the article does not say).",
              '<ol class="rows">{}</ol>'.format(rows))
    ans.append(("4 True, false or not given", ["{} {}".format(n, {"T": "T", "F": "F", "N": "NG"}[i["a"]]) for n, i in enumerate(d["tfn"], 1)]))

    # 5 vocabulary
    g = d["gap"]
    bank = sorted([i["a"] for i in g["items"]] + list(g.get("extra") or []), key=str.lower)
    t5 = task(5, "Vocabulary", "Complete the sentences with words from the box. Two words are not needed.",
              '<p class="bank">{}</p><ol class="rows">{}</ol>'.format(
                  "".join("<span>{}</span>".format(esc(w)) for w in bank),
                  "".join("<li>{}</li>".format(gap(i["s"])) for i in g["items"])))
    ans.append(("5 Vocabulary", ["{} {}".format(n, i["a"]) for n, i in enumerate(g["items"], 1)]))

    # 6 grammar
    gr = d["grammar"]
    verb = gr["kind"] == "verb"
    t6 = task(6, "Verb forms" if verb else "Word forms",
              "Write the correct form of the verb in brackets." if verb else
              "Use the word in brackets to make a word that fits the gap.",
              '<ol class="rows">{}</ol>'.format("".join(
                  '<li>{} <span class="cue">({})</span></li>'.format(gap(i["s"], "gap long"), esc(i["cue"].upper()))
                  for i in gr["items"])))
    ans.append(("6 " + ("Verb forms" if verb else "Word forms"),
                ["{} {}".format(n, i["a"].replace("|", " or ")) for n, i in enumerate(gr["items"], 1)]))

    # 7 linking words
    lk = d["focus"]
    lbank = sorted([i["a"].lower() for i in lk["items"]] + [x.lower() for x in lk.get("extra") or []])
    t7 = task(7, "Language focus: " + lk["type"],
              "Complete the sentences with words from the box. Two words are not needed. " + esc(lk["note"]),
              '<p class="bank">{}</p><ol class="rows">{}</ol>'.format(
                  "".join("<span>{}</span>".format(esc(w.lower())) for w in lbank),
                  "".join("<li>{}</li>".format(gap(i["s"])) for i in lk["items"])))
    ans.append(("7 Language focus", ["{} {}".format(n, i["a"]) for n, i in enumerate(lk["items"], 1)]))

    # 8 discussion
    talk = "<ol class='qs'>{}</ol>".format("".join("<li>{}</li>".format(esc(q)) for q in bullets(level + " talk about it")))
    t8 = task(8, "Talk about it", "Discuss in pairs or small groups. Give reasons for your answers.", talk)

    # 9 role-play, or for a Teens story its group activity with useful phrases
    sp = EX["speak"]
    phr = '<div class="phr"><h4>Useful phrases</h4><ul>{}</ul></div>'.format("".join("<li>{}</li>".format(esc(p)) for p in sp["phrases"]))
    if sp.get("a"):
        t9 = task(9, sp["title"], esc(sp["setup"]),
                  '<div class="cards"><div class="card"><h4>Student A · {ar}</h4><p>{at}</p></div>'
                  '<div class="card"><h4>Student B · {br}</h4><p>{bt}</p></div></div>{ph}<p class="after">{af}</p>'.format(
                      ar=esc(sp["a"]["role"]), at=esc(sp["a"]["text"]), br=esc(sp["b"]["role"]), bt=esc(sp["b"]["text"]),
                      ph=phr, af=esc(sp["after"])))
    else:
        t9 = task(9, sp["title"], esc(re.sub(r"\s+", " ", sec["Activity"])), phr)

    keyblock = ""
    if teacher:
        keyblock = '<section class="key"><h2 class="stage">Answer key</h2><dl>{}</dl>SUPPORT</section>'.format(
            "".join("<dt>{}</dt><dd>{}</dd>".format(esc(h), " &nbsp;·&nbsp; ".join(esc(x) for x in xs)) for h, xs in ans))

    teens = meta.get("audience", "").strip() == "teens"
    # a line for the teacher under the answer key; not on Teens sheets
    keyblock = keyblock.replace("SUPPORT", "" if teens else
                                '<p class="support">This worksheet is free. If it saved you time, you can support johnplusnews at <b>ko-fi.com/johnplusenglish</b></p>')
    foot = "{}{} · {} {}".format("Teens · " if teens else "", meta["title"], level, CEFR[level])
    return TEMPLATE.format(
        css=CSS.replace("FOOT", foot.replace('"', "'")).replace("FONTFACES", FACES), level=level, cefr=CEFR[level], tight=size, date=esc(meta.get("date-label", "")),
        who='Name <span class="line"></span>',
        title=esc(title), img=PICTURE, kicker=esc(meta.get("category", "") or "Teens") if teens else esc(meta.get("tags", "News").split(",")[0].strip()), t1=t1, t2=t2, t3=t3, t4=t4, t5=t5, t6=t6, t7=t7, t8=t8, t9=t9,
        key=keyblock)


TEMPLATE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title} ({level} {cefr})</title>
<style>{css}</style></head><body class="{tight}">
<header class="top"><span class="brand">john<b class="mk">plus</b>news</span><span class="who">{who}</span></header>
<div class="hero"><div><p class="kicker"><b>{kicker}</b> {date}</p><h1>{title}</h1><p class="lv"><b class="mk">{level}</b> {cefr}</p></div><img src="{img}" alt=""></div>
<h2 class="stage">Before you read</h2>
{t1}{t2}
<h2 class="stage brk">Read</h2>
{t3}
<h2 class="stage brk">After you read</h2>
{t4}{t5}{t6}{t7}
<h2 class="stage">Speak</h2>
{t8}{t9}
{key}
</body></html>"""

# The printed version of the site's magazine look (editorial.css): Newsreader Display for headings, Newsreader for
# reading and exercises, Outfit for small labels. Black and one blue, hairlines instead of boxes, and the yellow
# marker only on the name and the level, so a black and white printer loses nothing.
CSS = """
FONTFACES
@page{size:A4;margin:13mm 15mm 16mm;
  @bottom-left{content:"johnplusnews.com  ·  FOOT";font:7.5pt Outfit,sans-serif;color:#5c636e}
  @bottom-right{content:counter(page) " / " counter(pages);font:7.5pt Outfit,sans-serif;color:#5c636e}}
*{box-sizing:border-box}
html{font:11pt/1.4 Newsreader,Georgia,serif;color:#14171c;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{margin:0}
em,i{font-style:normal}
:root{--a:#1b4fd1;--line:#cfd3da;--mu:#555c67;--df:NewsDisplay,Newsreader,Georgia,serif;--sf:Outfit,sans-serif}
.mk{position:relative;z-index:0;font-weight:inherit}
.mk::before{content:"";position:absolute;z-index:-1;left:-.02em;right:-.02em;bottom:.12em;height:.34em;background:#ffd95a}
.top{display:flex;align-items:flex-end;padding-bottom:2.6mm;border-bottom:.8pt solid #14171c}
.brand{font:560 19pt/1 var(--df);letter-spacing:-.03em}
.who{margin-left:auto;font:400 9pt var(--sf);color:var(--mu)}
.line{display:inline-block;width:58mm;border-bottom:.4pt solid #14171c;margin-left:1.5mm;height:4mm;vertical-align:bottom}
.hero{display:flex;gap:8mm;align-items:flex-start;margin:5mm 0 0}
.hero>div{flex:1;min-width:0}.hero img{width:72mm;height:48mm;object-fit:cover;flex:none}
.kicker{margin:-.6mm 0 2mm;font:400 9pt var(--sf);color:var(--mu)}.kicker b{color:var(--a);font-weight:600;margin-right:1.4mm}
h1{font:560 25pt/1.02 var(--df);letter-spacing:-.025em;margin:0;text-wrap:balance}
.lv{margin:3.4mm 0 0;font:400 9pt var(--sf);color:var(--mu)}.lv b{font-size:11pt;font-weight:600;color:#14171c;margin-right:.8mm}
.stage{font:560 16.5pt/1.1 var(--df);letter-spacing:-.018em;margin:6mm 0 3.2mm;padding-top:2.6mm;border-top:.8pt solid #14171c;break-after:avoid}
.stage.brk{break-before:page;margin-top:0}
.task{margin:0 0 5mm;break-inside:avoid}
.task+.task{padding-top:3mm;border-top:.4pt solid var(--line)}
.task h3{display:flex;align-items:baseline;font:600 13pt/1.2 Newsreader,serif;margin:0 0 .8mm;letter-spacing:-.005em}
.num{width:8.7mm;flex:none;color:var(--a);font-weight:600;font-variant-numeric:lining-nums}
.how{margin:0 0 2.2mm 8.7mm;color:var(--mu);font:400 9pt/1.4 var(--sf)}.how b{font-weight:600;color:#14171c}
.task>ol,.task>div,.task>p.bank,.task>p.after{margin-left:8.7mm}
ol.qs,ol.rows{padding:0;margin-top:0;margin-bottom:0;list-style:none;counter-reset:q}
ol.qs li,ol.rows li{position:relative;counter-increment:q;padding-left:6.4mm;margin:0 0 1.5mm}
ol.qs li::before,ol.rows li::before{content:counter(q);position:absolute;left:0;color:var(--mu);font-variant-numeric:lining-nums}
ol.rows li{margin-bottom:2.3mm;line-height:1.6}
.gap{display:inline-block;width:29mm;border-bottom:.5pt solid #14171c;height:4.4mm;vertical-align:-.55mm;margin:0 1mm}
.gap.long{width:35mm}
.cue{font:500 8.4pt var(--sf);color:var(--mu);letter-spacing:.02em}
.bank{display:flex;flex-wrap:wrap;gap:1mm 6.5mm;padding:1.9mm 0;border:solid var(--line);border-width:.4pt 0;margin-top:0;margin-bottom:3mm;font-weight:600}
.kw{display:grid;grid-template-columns:52mm 1fr;gap:0 9mm}
.kw ol,.kw ul{margin:0;padding:0;list-style:none}
.kw li{display:flex;align-items:center;gap:2.2mm;height:8.6mm;line-height:1.1}
.kw-w{counter-reset:k}.kw-w li{counter-increment:k}
.kw-w li::before{content:counter(k);color:var(--mu);width:4.2mm;font-variant-numeric:lining-nums}
.kw-w b{font-weight:600}
.box{order:3;margin-left:auto;width:6.4mm;height:5.8mm;border:.5pt solid #14171c;border-radius:.6mm;flex:none}
.kw-m b{color:var(--a);font:600 9pt var(--sf);width:4.6mm;flex:none}
ol.rows li:has(.tfn){display:flex;align-items:flex-start;gap:6mm;line-height:1.35;margin:0;padding-top:1.7mm;padding-bottom:1.7mm}
ol.rows li:has(.tfn)+li{border-top:.4pt solid var(--line)}
.st{flex:1;min-width:0;padding-top:.2mm}
.tfn{display:flex;flex:none}
.tfn i{display:flex;align-items:center;justify-content:center;width:8.6mm;height:5.8mm;border:.5pt solid #7d8592;font:500 8.4pt var(--sf);color:#14171c}
.tfn i+i{border-left:0}.tfn i:first-child{border-radius:.8mm 0 0 .8mm}.tfn i:last-child{border-radius:0 .8mm .8mm 0}
.read .how{margin-bottom:4mm}
.task.read{break-inside:auto}
.task.read>.art{margin-left:0}
.sum{font:560 15pt/1.18 var(--df);letter-spacing:-.01em;margin:0 0 4mm;text-wrap:balance}
.cols{column-count:2;column-gap:9mm;column-rule:.4pt solid var(--line);font-size:10.6pt;line-height:1.45;text-wrap:pretty}
.cols p{margin:0 0 2.3mm;orphans:2;widows:2}
.pn{font:500 8pt var(--sf);color:var(--a);margin-right:1.6mm}
.src{font:400 7.5pt var(--sf);color:var(--mu);margin:3mm 0 0}
.cards{display:grid;grid-template-columns:1fr 1fr;gap:9mm;margin-bottom:3mm}
.card h4,.phr h4{font:600 9pt var(--sf);margin:0 0 1mm}
.card p{margin:0}
.phr{border-top:.4pt solid var(--line);padding-top:2.4mm}
.phr ul{margin:0;padding:0;list-style:none;columns:2;column-gap:9mm}
.phr li{margin:0 0 .8mm;break-inside:avoid}
.after{margin-top:2.6mm;margin-bottom:0;font-weight:500}
.roomy{font-size:12pt}
.roomy .how,.roomy .cue,.roomy .kw-m b,.roomy .card h4,.roomy .phr h4,.roomy .kicker,.roomy .lv{font-size:9.6pt}.roomy .lv b{font-size:12pt}
.roomy h1{font-size:28pt}.roomy .task h3{font-size:14pt}
.roomy .cols{font-size:11.7pt;line-height:1.48}.roomy .cols p{margin-bottom:2.8mm}
.roomy ol.rows li{margin-bottom:3mm}.roomy ol.qs li{margin-bottom:2mm}.roomy .kw li{height:9.4mm}
.roomy ol.rows li:has(.tfn){margin:0;padding-top:2.2mm;padding-bottom:2.2mm}
.roomy .key,.roomy .key dt{font-size:11.5pt}
.tight{font-size:10.4pt}
.tight h1{font-size:22pt}.tight .hero img{width:63mm;height:42mm}
.tight .task{margin-bottom:3.2mm}.tight .task+.task{padding-top:2.2mm}
.tight ol.rows li{margin-bottom:1.3mm;line-height:1.48}
.tight ol.rows li:has(.tfn){margin:0;padding-top:1.2mm;padding-bottom:1.2mm}
.tight ol.qs li{margin-bottom:.9mm}
.tight .stage{margin-top:3.6mm;margin-bottom:2.2mm;padding-top:2mm;font-size:15pt}.tight .stage.brk{margin-top:0}
.tight .bank{padding:1.3mm 0;margin-bottom:2mm}
.tight .kw li{height:7.8mm}
.tight .cards{margin-bottom:2mm}
.tight .cols{font-size:10.1pt;line-height:1.4}.tight .cols p{margin-bottom:1.8mm}
.tight .sum{margin-bottom:2.6mm;font-size:13.5pt}
.key{break-before:page}.key .stage{margin-top:0}
.support{margin:9mm 0 0;padding-top:3.4mm;border-top:.4pt solid var(--line);font:400 9pt var(--sf);color:var(--mu)}.support b{color:#14171c;font-weight:600}
.key dl{margin:0}.key dt{font-weight:600;margin:3.6mm 0 .5mm}.key dd{margin:0}
"""

def font_faces(tmp):
    """One plain font file per weight. Chrome turns a variable font into drawn shapes in a PDF, which
    is four times the size; fixed weights are embedded as small font subsets."""
    wanted = [("Outfit", "outfit-latin", {}, (400, 500, 600, 700)), ("Newsreader", "newsreader-latin", {"opsz": 12}, (400, 500, 600))]
    # the headline face is already one fixed weight
    display = '@font-face{{font-family:NewsDisplay;src:url({}) format("woff2")}}'.format((REPO / "static" / "fonts" / "newsreader-display.woff2").as_uri())
    try:
        from fontTools.ttLib import TTFont
        from fontTools.varLib import instancer
    except ImportError:
        return display + "".join('@font-face{{font-family:{};src:url({}) format("woff2");font-weight:100 900}}'.format(
            fam, (REPO / "static" / "fonts" / (name + ".woff2")).as_uri()) for fam, name, _, _ in wanted)
    out = []
    for fam, name, fixed, weights in wanted:
        for w in weights:
            font = TTFont(str(REPO / "static" / "fonts" / (name + ".woff2")))
            axes = {a.axisTag for a in font["fvar"].axes}
            pin = {k: v for k, v in dict(fixed, wght=w).items() if k in axes}
            font = instancer.instantiateVariableFont(font, pin)
            font.flavor = None
            dest = Path(tmp) / "{}-{}.ttf".format(name, w)
            font.save(str(dest))
            out.append('@font-face{{font-family:{};src:url({}) format("truetype");font-weight:{}}}'.format(fam, dest.as_uri(), w))
    return display + "".join(out)


def picture(tmp):
    """The picture is printed 72mm wide, so a 640px copy is plenty and keeps the file small."""
    src = REPO / "static" / "images" / "thumbs" / Path(meta["image"]).name
    try:
        from PIL import Image
    except ImportError:
        return src.as_uri()
    im = Image.open(src).convert("RGB")
    im.thumbnail((640, 640))
    dest = Path(tmp) / "picture.jpg"
    im.save(dest, "JPEG", quality=72, optimize=True)
    return dest.as_uri()


OUT.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    FACES = font_faces(tmp)
    PICTURE = picture(tmp)
    for lv in LEVELS:
        name = "{}-{}-{}".format(SLUG, lv.lower(), CEFR[lv].replace("/", "-").lower())
        page = Path(tmp) / (name + ".html")
        pdf = OUT / (name + ".pdf")
        # four pages of lesson and one of answers: the largest of three sizes that keeps to that
        for size in ("roomy", "", "tight"):
            page.write_text(sheet(lv, True, size), encoding="utf-8")
            subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=4000",
                            "--user-data-dir=" + tmp + "/chrome", "--print-to-pdf=" + str(pdf), page.as_uri()], check=True, capture_output=True)
            pages = len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes()))
            if pages <= 5:
                break
        print(pdf.relative_to(REPO), pdf.stat().st_size // 1024, "KB", pages, "pages", size or "normal")
