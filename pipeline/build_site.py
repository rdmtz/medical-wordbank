"""Generate the Treasure Chest download page from the Claude Design handoff.

    python3 pipeline/build_site.py

Renders design/Medical-Wordbank.dc.html (a React/`support.js` mockup) into a
standalone static page — the POPper pattern: plain HTML + inline CSS + a little
vanilla JS, no framework, no build step.

The design's look, layout and voice are reproduced faithfully. Its *content* was
placeholder ("~150,000 words", `cardiology-core.csv`, 11 invented specialties),
so all data is injected from output/wispr-packs/packs.json and the master CSV —
meaning the page can never drift out of sync with the actual files again.

Output: site/index.html  (+ site/assets/, site/packs/)
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PACKS = ROOT / "output" / "wispr-packs"
MASTER = ROOT / "output" / "master"
GITHUB = "https://github.com/rdmtz/medical-wordbank"
# Live at: https://staghorn.ai/treasure/medical-wordbank-for-wispr/
# Deploy: rsync site/ -> staghorn.ai repo treasure/medical-wordbank-for-wispr/

# --- design tokens (lifted from the handoff) --------------------------------
C = dict(bg="#f8f3ee", ink="#221b13", accent="#c2532c", accent_dk="#7c2f12",
         green="#43573e", green_dk="#2c3b29", cream="#f9eed3", panel="#fbf6ef",
         muted="#6f6457", soft="#8a7f72", faint="#b0a598", body="#4d443a",
         sage="#e8ecdd", sand="#f5ede5")


def _fmt(n: int) -> str:
    return f"{n:,}"


def gather() -> dict:
    packs = json.loads((PACKS / "packs.json").read_text(encoding="utf-8"))
    rows = list(csv.DictReader(open(MASTER / "medical-wordbank-master.csv", encoding="utf-8")))
    cats = Counter(r["category"] for r in rows)

    def group(tier):
        return sorted(packs["tiers"][tier], key=lambda g: -g["terms"])

    specialties = []
    for g in sorted(packs["tiers"]["specialty"], key=lambda g: g["pack"]):
        specialties.append({
            "name": g["pack"],
            "terms": g["terms"],
            "files": [{"name": Path(f["file"]).name, "href": "packs/" + f["file"],
                       "terms": f["terms"]} for f in sorted(g["files"], key=lambda f: f["part"])],
        })

    starter = [{"name": Path(f["file"]).name, "href": "packs/" + f["file"], "terms": f["terms"]}
               for g in group("start") for f in g["files"]]
    universal = [{"pack": g["pack"], "name": Path(g["files"][0]["file"]).name,
                  "href": "packs/" + g["files"][0]["file"], "terms": g["terms"]}
                 for g in group("universal")]
    complete = [{"pack": g["pack"], "terms": g["terms"], "files": len(g["files"])}
                for g in group("complete")]

    words = json.loads((ROOT / "data" / "curated" / "showcase_words.json").read_text(encoding="utf-8"))
    # Only showcase words that are actually IN the wordbank — never advertise a
    # word we don't ship.
    have = {r["term"].lower() for r in rows}
    words = [w for w in words if w["t"].lower() in have]

    return dict(total=len(rows), cats=cats, specialties=specialties, starter=starter,
                universal=universal, complete=complete, words=words,
                pack_files=sum(len(g["files"]) for t in packs["tiers"].values() for g in t))


def render(d: dict) -> str:
    total, cats = d["total"], d["cats"]
    stats = (f"{_fmt(total)} words &amp; phrases · {_fmt(cats['medications'])} drug names "
             f"· {len(d['specialties'])} specialties")

    def dl_row(name, href, terms, last=False):
        bb = "border-bottom:1.5px dashed rgba(34,27,19,.25);" if last else ""
        return (f'<a class="dl" href="{href}" download style="display:flex;justify-content:space-between;'
                f'align-items:center;gap:16px;border-top:1.5px dashed rgba(34,27,19,.25);{bb}'
                f'padding:9px 4px;text-decoration:none;color:{C["ink"]};">'
                f'<span style="font:600 13px ui-monospace,Menlo,monospace;">{name}</span>'
                f'<span style="display:flex;align-items:center;gap:14px;">'
                f'<span style="font:500 12px ui-monospace,Menlo,monospace;color:#a05a3a;">{_fmt(terms)} words</span>'
                f'<span style="color:{C["accent"]};font-size:16px;">↓</span></span></a>')

    starter_rows = "".join(dl_row(f["name"], f["href"], f["terms"], i == len(d["starter"]) - 1)
                           for i, f in enumerate(d["starter"]))
    starter_total = sum(f["terms"] for f in d["starter"])

    universal_rows = "".join(
        f'<a class="dl" href="{u["href"]}" download style="display:flex;justify-content:space-between;'
        f'align-items:center;gap:16px;border-top:1.5px dashed rgba(34,27,19,.25);padding:10px 4px;'
        f'text-decoration:none;color:{C["ink"]};"><span><strong style="font-size:14px;">{u["pack"]}</strong>'
        f'<span style="font:500 12px ui-monospace,Menlo,monospace;color:{C["faint"]};"> · {u["name"]}</span></span>'
        f'<span style="display:flex;align-items:center;gap:14px;">'
        f'<span style="font:500 12px ui-monospace,Menlo,monospace;color:#a05a3a;">{_fmt(u["terms"])}</span>'
        f'<span style="color:{C["accent"]};font-size:16px;">↓</span></span></a>' for u in d["universal"])

    complete_rows = "".join(
        f'<li style="padding:3px 0;"><strong>{c["pack"]}</strong> — {_fmt(c["terms"])} words '
        f'<span style="color:{C["faint"]};">({c["files"]} file{"s" if c["files"] != 1 else ""})</span></li>'
        for c in d["complete"])

    faq = [
        ("Is it really free?", "yes, but go on ↓",
         f'Free forever, open source, <strong>CC BY 4.0</strong>. No email, no account, no "premium tier." '
         f'Download it, use it, share it, fork it — just credit the wordbank when you do. '
         f'<a href="{GITHUB}">The whole thing lives on GitHub ↗</a>'),
        ("Which dictation apps does it work with?", "quite a few ↓",
         "It's built for <strong>Wispr Flow</strong>'s Dictionary bulk import — that's what the pack sizes "
         "are shaped around. The plain word lists also suit anything else that accepts custom vocabulary: "
         "Dragon word lists, Apple Voice Control vocabulary, or Whisper prompts/hotwords. "
         "(Whisper takes a short prompt rather than a big list, so use the starter pack there, not the lot.)"),
        ("Wispr only lets me import 1,000 words at a time. Help?",
         "that's the whole design ↓",
         "That is exactly what the packs are for. Every file stays under Wispr's 1,000-item and 3&nbsp;MB "
         "limits, so you can load the specialties you actually use. Grab the starter, add your specialty, "
         "and you're done in about four files."),
        ("Where do the words come from?", "public terminologies ↓",
         "Compiled from public-domain US government terminologies — <strong>MeSH</strong> (National Library "
         "of Medicine), <strong>ICD-10-CM</strong> (CDC/CMS), <strong>Drugs@FDA</strong> and "
         "<strong>openFDA</strong>, and <strong>CDC CVX</strong> vaccine codes — plus hand-curated "
         "abbreviation, eponym and top-prescribed-drug lists. Everything is extracted, de-duplicated and "
         "quality-audited by an open pipeline you can read and re-run yourself."),
        ("Why isn't every medical word in here?", "on purpose ↓",
         "Because your dictation software already knows ordinary English. Adding <em>heart</em>, "
         "<em>pain</em> or <em>cancer</em> to a custom dictionary does nothing — and stuffing in tens of "
         "thousands of words it already knows can actually make recognition worse. So we filter ordinary "
         "English out and keep the specialty vocabulary it genuinely fumbles."),
        ("I found a mistake — can I suggest a word?", "please do ↓",
         f'Please do. <a href="{GITHUB}/issues">Open an issue or a pull request on GitHub</a> — '
         f'every suggestion gets read.'),
        ("Who is Dr. M?", "a real one ↓",
         "A real doctor with red hair, two dogs, and strong feelings about autocorrect. "
         "The wordbank started as her personal dictionary."),
    ]
    faq_html = "".join(
        f'<details style="border-top:2px dashed rgba(34,27,19,.3);padding:18px 6px;">'
        f'<summary style="font-family:\'Young Serif\',serif;font-size:19px;cursor:pointer;list-style:none;'
        f'display:flex;justify-content:space-between;align-items:center;gap:12px;">{q}'
        f'<span style="color:{C["accent"]};font-family:\'Caveat\',cursive;font-size:24px;">{hint}</span></summary>'
        f'<p style="margin:12px 0 0;font-size:15px;line-height:1.7;color:{C["body"]};max-width:64ch;">{a}</p>'
        f'</details>' for q, hint, a in faq)

    steps = [
        ("1", "Flip it on", "In Wispr Flow, open Settings → Experimental and toggle on <strong>Bulk import</strong>."),
        ("2", "Grab a pack", 'Grab the <a href="#downloads" style="color:%s;">starter pack and your specialty</a> above — every file fits the cap.' % C["accent"]),
        ("3", "Hit Import", "On the Dictionary tab, click <strong>Import</strong> in the top-right corner."),
        ("4", "Drop the file", "Drag the CSV in and check the preview — duplicates get skipped automatically."),
        ("5", "Say the magic words", "Click <strong>Import</strong> to finish. New words wear a tiny upload badge. Dictate away."),
    ]
    radii = ["16px 7px 18px 6px / 6px 18px 7px 16px", "7px 16px 6px 18px / 18px 6px 16px 7px",
             "18px 6px 16px 7px / 7px 16px 6px 18px", "6px 18px 7px 16px / 16px 7px 18px 6px",
             "16px 7px 18px 6px / 6px 18px 7px 16px"]
    steps_html = ""
    for i, (n, t, body) in enumerate(steps):
        extra = ('<img src="assets/high-five.png" alt="High five!" style="margin-top:auto;height:66px;'
                 'width:auto;align-self:center;">') if i == 4 else ""
        steps_html += (
            f'<div style="background:{C["panel"]};border:1.5px solid rgba(34,27,19,.7);border-radius:{radii[i]};'
            f'padding:18px 16px;display:flex;flex-direction:column;gap:8px;">'
            f'<div style="font-family:\'Young Serif\',serif;font-size:26px;color:{C["accent"]};">{n}</div>'
            f'<div style="font-weight:800;font-size:14px;">{t}</div>'
            f'<div style="font-size:12.5px;line-height:1.55;color:{C["muted"]};">{body}</div>{extra}</div>')

    data = json.dumps({"words": d["words"], "specialties": d["specialties"]}, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dr. M's Super Duper Medical Wordbank — a free, open medical dictionary for dictation</title>
<meta name="description" content="A lovingly curated, free medical vocabulary — {_fmt(total)} specialty words, phrases, drug names, abbreviations, procedures and anatomy terms — built for Wispr Flow. Free, open, CC BY 4.0.">
<meta name="referrer" content="strict-origin-when-cross-origin">
<link rel="icon" href="favicon.svg">
<meta property="og:title" content="Dr. M's Super Duper Medical Wordbank">
<meta property="og:description" content="A free, open medical vocabulary for dictation. {_fmt(total)} specialty words, Wispr Flow-ready.">
<meta property="og:type" content="website">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Young+Serif&family=Caveat:wght@400..700&family=Nunito+Sans:ital,opsz,wght@0,6..12,300..800;1,6..12,300..800&display=swap" rel="stylesheet">
<style>
  body{{margin:0;background:{C["bg"]};color:{C["ink"]};font-family:'Nunito Sans',sans-serif;overflow-x:hidden;}}
  a{{color:{C["accent"]};}} a:hover{{color:#9a3d1a;}}
  .wrap{{max-width:1160px;margin:0 auto;padding:0 40px;}}
  .btn{{display:inline-block;background:{C["accent"]};color:#fff8f2;text-decoration:none;font-weight:800;font-size:15px;padding:15px 28px;border:1.5px solid {C["accent_dk"]};border-radius:16px 5px 14px 6px / 6px 14px 5px 16px;box-shadow:2px 3px 0 rgba(34,27,19,.8);transition:transform .12s,box-shadow .12s;}}
  .btn:hover{{transform:translateY(-2px);box-shadow:2px 5px 0 rgba(34,27,19,.8);color:#fff8f2;}}
  .btn2{{display:inline-block;background:{C["sand"]};color:{C["ink"]};text-decoration:none;font-weight:800;font-size:15px;padding:15px 26px;border:1.5px solid {C["ink"]};border-radius:6px 15px 5px 16px / 16px 5px 15px 6px;transition:transform .12s;}}
  .btn2:hover{{transform:translateY(-2px);color:{C["ink"]};}}
  .btn3{{display:inline-block;background:{C["green"]};color:#fff8f2;text-decoration:none;font-weight:800;font-size:15px;padding:14px 24px;border:1.5px solid {C["green_dk"]};border-radius:5px 16px 6px 14px / 14px 6px 16px 5px;box-shadow:2px 3px 0 rgba(34,27,19,.8);transition:transform .12s,box-shadow .12s;}}
  .btn3:hover{{transform:translateY(-2px);box-shadow:2px 5px 0 rgba(34,27,19,.8);color:#fff8f2;}}
  .tag{{margin:0;background:{C["cream"]};border:1px solid rgba(34,27,19,.3);padding:8px 16px;font-family:'Young Serif',serif;font-weight:400;font-size:19px;box-shadow:0 2px 4px rgba(34,27,19,.1);}}
  .hand{{font-family:'Caveat',cursive;}}
  .dl:hover{{background:#f3ebe1;}}
  .chip{{padding:9px 14px;font-family:'Nunito Sans',sans-serif;font-weight:800;font-size:13px;cursor:pointer;box-shadow:0 2px 3px rgba(34,27,19,.08);border-radius:12px 5px 10px 6px / 6px 10px 5px 12px;background:{C["cream"]};color:{C["ink"]};border:1.5px solid rgba(34,27,19,.25);}}
  .chip[aria-pressed="true"]{{background:{C["accent"]};color:#fff8f2;border-color:{C["accent_dk"]};}}
  @keyframes wordIn{{from{{opacity:0;transform:translateY(16px);filter:blur(5px);}}to{{opacity:1;transform:translateY(0);filter:blur(0);}}}}
  @keyframes breathe{{0%,100%{{transform:translateY(0);}}50%{{transform:translateY(-5px);}}}}
  @keyframes sway{{0%,100%{{transform:rotate(6deg);}}50%{{transform:rotate(12deg);}}}}
  .breathe{{animation:breathe 7s ease-in-out infinite;}} .sway{{animation:sway 5s ease-in-out infinite;}}
  @media (max-width:820px){{
    .wrap{{padding:0 20px;}}
    .wordbox{{padding:36px 24px 32px!important;}}
    .shufbtn{{position:static!important;transform:none!important;margin-top:18px;}}
    h1{{font-size:34px!important;}}
    /* the wobbly panels carry big horizontal padding that overflows a phone */
    .panel-pad{{padding:30px 20px 24px!important;}}
    /* flex children carry min-width:260-380px for desktop columns; on a phone
       those floors are what actually push the page sideways. */
    .panel-pad *{{min-width:0!important;}}
    section img{{max-width:100%;height:auto;}}
  }}
  img{{max-width:100%;}}
  @media (prefers-reduced-motion:reduce){{ *{{animation:none!important;transition:none!important;}} }}
</style>
</head>
<body>
<div class="wrap">

  <header style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 20px;padding:26px 0 14px;">
    <div style="display:flex;align-items:center;gap:10px;">
      <img src="assets/staghorn-logo.png" alt="Staghorn antler mark" style="height:26px;width:auto;">
      <span class="hand" style="font-size:22px;color:{C["green"]};">from the Staghorn Treasure Chest, with ♥</span>
    </div>
    <nav class="hand" style="display:flex;flex-wrap:wrap;align-items:center;gap:6px 22px;font-size:21px;">
      <a href="#word" style="color:{C["muted"]};text-decoration:none;">one random word</a>
      <a href="#downloads" style="color:{C["muted"]};text-decoration:none;">downloads</a>
      <a href="#wispr" style="color:{C["muted"]};text-decoration:none;">wispr guide</a>
      <a href="#why" style="color:{C["muted"]};text-decoration:none;">why</a>
      <a href="#faq" style="color:{C["muted"]};text-decoration:none;">faq</a>
      <a href="{GITHUB}" style="color:{C["accent"]};text-decoration:none;">peek at the GitHub →</a>
    </nav>
  </header>
  <div style="border-top:2px dashed rgba(34,27,19,.35);"></div>

  <section style="display:flex;flex-wrap:wrap;gap:48px 56px;align-items:center;padding:52px 0 60px;">
    <div style="position:relative;padding:10px;flex:1 1 400px;min-width:320px;max-width:520px;">
      <div style="position:absolute;inset:0;border:1.5px solid rgba(34,27,19,.7);border-radius:255px 18px 225px 18px / 18px 225px 18px 255px;"></div>
      <div style="position:absolute;top:-11px;left:50%;transform:translateX(-50%) rotate(-3deg);width:110px;height:26px;background:rgba(224,90,30,.16);border:1px solid rgba(224,90,30,.28);"></div>
      <img class="breathe" src="assets/dr-m-reading-dogs.png" alt="Dr. M reading The Medical Word Bank, flanked by her dogs Blueberry and Stevie" style="width:100%;height:auto;display:block;">
      <span class="hand" style="position:absolute;bottom:-10px;right:8px;font-size:18px;color:{C["soft"]};transform:rotate(-2deg);">blueberry, dr. m &amp; stevie</span>
      <img class="sway" src="assets/heart-doodle.png" alt="" style="position:absolute;top:-18px;right:-8px;height:34px;">
    </div>
    <div style="display:flex;flex-direction:column;align-items:flex-start;gap:20px;flex:1 1 420px;min-width:280px;">
      <span class="hand" style="font-size:24px;color:{C["accent"]};transform:rotate(-1.5deg);">free! open source! lovingly curated!</span>
      <h1 style="margin:0;font-family:'Young Serif',serif;font-weight:400;font-size:50px;line-height:1.25;text-wrap:pretty;">Dr. M's Super Duper<br>Medical Wordbank</h1>
      <p style="margin:0;font-size:17px;line-height:1.7;color:{C["body"]};max-width:54ch;text-wrap:pretty;">A lovingly curated collection of medical words, phrases, drug names, abbreviations, procedures, and anatomy terms — built to make medical dictation dramatically better.</p>
      <div style="display:flex;gap:14px;align-items:center;flex-wrap:wrap;">
        <a class="btn" href="#downloads">Download free</a>
        <a class="btn2" href="{GITHUB}">View on GitHub</a>
        <span class="hand" style="font-size:19px;color:{C["soft"]};">no email. no catch. ♥</span>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:10px;">
        <span style="background:{C["cream"]};border:1px solid rgba(34,27,19,.25);padding:6px 12px;font-weight:700;font-size:12px;transform:rotate(1.2deg);box-shadow:0 2px 3px rgba(34,27,19,.08);">Wispr Flow</span>
        <span style="background:{C["cream"]};border:1px solid rgba(34,27,19,.25);padding:6px 12px;font-weight:700;font-size:12px;transform:rotate(-0.8deg);box-shadow:0 2px 3px rgba(34,27,19,.08);">Dragon</span>
        <span style="background:{C["cream"]};border:1px solid rgba(34,27,19,.25);padding:6px 12px;font-weight:700;font-size:12px;transform:rotate(1.8deg);box-shadow:0 2px 3px rgba(34,27,19,.08);">Apple Voice Control</span>
        <span style="background:{C["sage"]};border:1px solid rgba(67,87,62,.35);padding:6px 12px;font-weight:700;font-size:12px;transform:rotate(-1.2deg);color:{C["green"]};box-shadow:0 2px 3px rgba(34,27,19,.08);">free forever, promise</span>
      </div>
      <div class="hand" style="font-size:20px;color:{C["muted"]};">{stats} <span style="color:{C["faint"]};">(still counting!)</span></div>
    </div>
  </section>

  <section id="word" style="padding:18px 0 0;scroll-margin-top:24px;">
    <div style="display:flex;align-items:center;gap:16px;padding:6px 0 30px;flex-wrap:wrap;">
      <h2 class="tag" style="transform:rotate(-1.4deg);">one random word</h2>
      <span class="hand" style="font-size:21px;color:{C["soft"]};">side effects may include spontaneous vocabulary ↓</span>
    </div>
    <div class="wordbox" style="position:relative;padding:56px 240px 52px 60px;border:1.5px solid rgba(34,27,19,.75);border-radius:255px 20px 225px 20px / 20px 225px 20px 255px;background:{C["panel"]};">
      <div style="position:absolute;top:-12px;left:64px;transform:rotate(-2.5deg);width:96px;height:24px;background:rgba(67,87,62,.14);border:1px solid rgba(67,87,62,.25);"></div>
      <div id="wcat" style="display:inline-block;background:{C["sage"]};border:1px solid rgba(67,87,62,.35);color:{C["green"]};padding:4px 12px;font-weight:800;font-size:12px;transform:rotate(-1deg);margin-bottom:20px;">—</div>
      <div id="wbox" style="min-width:0;"></div>
      <div class="hand" style="margin-top:18px;font-size:24px;color:{C["muted"]};">say: <span id="wsay" style="color:{C["accent"]};"></span></div>
      <button id="shuf" class="shufbtn" title="Another word, please" style="position:absolute;top:50%;right:64px;transform:translateY(-50%) rotate(1.5deg);border:1.5px solid {C["accent_dk"]};background:{C["accent"]};color:#fff8f2;font-family:'Nunito Sans',sans-serif;font-weight:800;font-size:15px;padding:14px 20px;border-radius:14px 5px 16px 6px / 6px 16px 5px 14px;cursor:pointer;box-shadow:2px 3px 0 rgba(34,27,19,.8);">another, please ↻</button>
    </div>
    <div style="display:flex;justify-content:flex-end;align-items:flex-end;gap:10px;padding:6px 20px 0;">
      <span id="shufcount" class="hand" style="font-size:18px;color:{C["faint"]};margin-bottom:10px;">shuffled zero times so far — the baby approves</span>
      <img class="breathe" src="assets/baby-stethoscope.png" alt="Baby cheering with a stethoscope" style="height:100px;width:auto;">
    </div>
  </section>

  <section id="downloads" style="padding:56px 0 0;scroll-margin-top:24px;">
    <div style="display:flex;align-items:center;gap:16px;padding-bottom:8px;flex-wrap:wrap;">
      <h2 class="tag" style="transform:rotate(1deg);">take it home</h2>
      <span class="hand" style="font-size:21px;color:{C["soft"]};">two ways in — build a kit, or take it all</span>
    </div>
    <p style="margin:0 0 34px;font-size:15px;line-height:1.6;color:{C["muted"]};max-width:62ch;text-wrap:pretty;">Wispr caps every import at 1,000 words, so the bank ships as small packs instead of one giant file. There are two ways to take it home.</p>

    <div class="panel-pad" style="position:relative;border:2px solid {C["accent_dk"]};border-radius:255px 22px 225px 22px / 22px 225px 22px 255px;background:{C["panel"]};padding:38px 40px 32px;box-shadow:3px 4px 0 rgba(34,27,19,.18);">
      <div style="position:absolute;top:-16px;left:36px;background:{C["accent"]};color:#fff8f2;border:1.5px solid {C["accent_dk"]};padding:6px 14px;font-family:'Young Serif',serif;font-size:16px;transform:rotate(-2deg);">path one · build your kit</div>

      <div style="display:flex;gap:22px;">
        <div style="flex:0 0 34px;font-family:'Young Serif',serif;font-size:26px;color:{C["accent"]};line-height:1;padding-top:2px;">1.</div>
        <div style="flex:1;min-width:0;display:flex;flex-wrap:wrap;gap:16px 36px;align-items:center;">
          <div style="flex:1 1 380px;min-width:260px;display:flex;flex-direction:column;gap:12px;">
            <h3 style="margin:0;font-family:'Young Serif',serif;font-weight:400;font-size:24px;">Everyone starts here</h3>
            <p style="margin:0;font-size:15px;line-height:1.65;color:{C["body"]};max-width:52ch;">Core clinical vocabulary plus the most-dictated drug names — two files that both fit Wispr's cap.</p>
            <div style="display:flex;flex-direction:column;">{starter_rows}</div>
            <div style="display:flex;align-items:center;gap:16px;flex-wrap:wrap;">
              <span class="hand" style="font-size:20px;color:{C["soft"]};">if you grab one thing, grab these — {_fmt(starter_total)} words</span>
            </div>
          </div>
          <img class="breathe" src="assets/balloons.png" alt="Dr. M taking off with balloons" style="height:150px;width:auto;flex:0 0 auto;">
        </div>
      </div>

      <div style="border-top:2px dashed rgba(34,27,19,.22);margin:28px 0;"></div>

      <div style="display:flex;gap:22px;">
        <div style="flex:0 0 34px;font-family:'Young Serif',serif;font-size:26px;color:{C["accent"]};line-height:1;padding-top:2px;">2.</div>
        <div style="flex:1;min-width:0;display:flex;flex-direction:column;">
          <div style="display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;">
            <h3 style="margin:0;font-family:'Young Serif',serif;font-weight:400;font-size:24px;">Add your specialty</h3>
            <span class="hand" style="font-size:20px;color:{C["green"]};">pick yours → grab your files → done</span>
          </div>
          <div id="chips" style="display:flex;flex-wrap:wrap;gap:10px;margin-top:16px;"></div>
          <div style="margin-top:18px;border:1.5px solid rgba(34,27,19,.45);border-radius:16px 225px 16px 255px / 255px 16px 225px 16px;background:{C["sand"]};padding:22px 30px 20px;">
            <div style="display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;">
              <h4 id="selname" style="margin:0;font-family:'Young Serif',serif;font-weight:400;font-size:21px;"></h4>
              <span id="seljourney" class="hand" style="font-size:20px;color:{C["green"]};"></span>
            </div>
            <div id="selfiles" style="display:flex;flex-direction:column;margin-top:10px;"></div>
            <div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;border-top:1.5px dashed rgba(34,27,19,.25);padding-top:14px;">
              <span class="hand" style="font-size:19px;color:{C["soft"]};">every file fits Wispr's 1,000-word cap</span>
              <a href="#wispr" class="hand" style="font-size:19px;color:{C["accent"]};text-decoration:none;">then follow the import guide ↓</a>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div style="display:flex;align-items:center;gap:18px;margin:30px 0;">
      <div style="flex:1;border-top:2px dashed rgba(34,27,19,.25);"></div>
      <span class="hand" style="font-size:28px;color:{C["soft"]};transform:rotate(-2deg);">or</span>
      <div style="flex:1;border-top:2px dashed rgba(34,27,19,.25);"></div>
    </div>

    <div class="panel-pad" style="position:relative;border:2px solid {C["green"]};border-radius:22px 255px 22px 225px / 225px 22px 255px 22px;background:{C["panel"]};padding:32px 40px 28px;display:flex;flex-wrap:wrap;gap:20px 40px;align-items:center;box-shadow:3px 4px 0 rgba(34,27,19,.18);">
      <div style="position:absolute;top:-16px;left:36px;background:{C["green"]};color:#fff8f2;border:1.5px solid {C["green_dk"]};padding:6px 14px;font-family:'Young Serif',serif;font-size:16px;transform:rotate(1.5deg);">path two · take it all</div>
      <div style="flex:1 1 380px;min-width:280px;display:flex;flex-direction:column;gap:12px;">
        <h3 style="margin:6px 0 0;font-family:'Young Serif',serif;font-weight:400;font-size:26px;">Download everything</h3>
        <p style="margin:0;font-size:15px;line-height:1.65;color:{C["body"]};max-width:54ch;">The exact same files as path one, zipped: the starter packs, every specialty pack, and the complete sets — each already sliced to fit Wispr's cap. Import the packs you want, ignore the rest.</p>
        <div style="display:flex;align-items:center;gap:16px;flex-wrap:wrap;padding-top:4px;">
          <a class="btn3" href="packs/wordbank-all-packs.zip" download>Download everything (.zip) ↓</a>
          <span style="font:500 11px ui-monospace,Menlo,monospace;color:{C["green"]};">{d["pack_files"]} files · {_fmt(total)} words</span>
        </div>
      </div>
      <img class="breathe" src="assets/sailboat.png" alt="The crew shipping the whole fleet by sailboat" style="height:150px;width:auto;flex:0 0 auto;">
    </div>

    <div style="margin-top:36px;border-top:2px dashed rgba(34,27,19,.3);padding-top:16px;display:flex;flex-direction:column;gap:10px;">
      <div style="display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;">
        <h3 style="margin:0;font-family:'Young Serif',serif;font-weight:400;font-size:16px;color:{C["muted"]};">neither — just want one big file? for builders &amp; the curious</h3>
        <span style="font:500 10px ui-monospace,Menlo,monospace;color:#a05a3a;">⚠ master files are way over Wispr's 1,000-word cap — for building things, not importing</span>
      </div>
      <div style="display:flex;gap:8px 26px;flex-wrap:wrap;align-items:baseline;font-size:13.5px;font-weight:800;">
        <a href="master/wordbank-complete.txt" download style="color:{C["muted"]};text-decoration:none;border-bottom:1.5px dashed rgba(34,27,19,.3);">wordbank-complete.txt ↓</a>
        <a href="master/wordbank-complete.json" download style="color:{C["muted"]};text-decoration:none;border-bottom:1.5px dashed rgba(34,27,19,.3);">wordbank-complete.json ↓</a>
        <a href="master/medical-wordbank-master.csv" download style="color:{C["muted"]};text-decoration:none;border-bottom:1.5px dashed rgba(34,27,19,.3);">wordbank-master.csv ↓</a>
        <a href="{GITHUB}" style="color:{C["accent"]};text-decoration:none;">browse everything on GitHub →</a>
      </div>
      <div style="margin-top:14px;border-top:1.5px dashed rgba(34,27,19,.2);padding-top:12px;">
        <div class="hand" style="font-size:19px;color:{C["soft"]};margin-bottom:4px;">useful to everyone, whatever your specialty:</div>
        {universal_rows}
      </div>
    </div>
    <div style="display:flex;justify-content:flex-end;align-items:flex-end;gap:10px;padding:6px 8px 0;">
      <span class="hand" style="font-size:18px;color:{C["soft"]};margin-bottom:16px;">Stevie &amp; Blueberry guard the download links!</span>
      <img src="assets/dogs-pair.png" alt="Blueberry and Stevie sitting guard beside the download links" style="height:108px;width:auto;">
    </div>
  </section>

  <section id="wispr" style="padding:48px 0 0;scroll-margin-top:24px;">
    <div style="display:flex;align-items:center;gap:16px;padding-bottom:8px;flex-wrap:wrap;">
      <h2 class="tag" style="transform:rotate(-1deg);">get it into Wispr Flow</h2>
      <span class="hand" style="font-size:21px;color:{C["soft"]};">five tiny steps, two minutes flat</span>
    </div>
    <p style="margin:0 0 26px;font-size:15px;line-height:1.6;color:{C["muted"]};max-width:62ch;">Wispr caps each import at 1,000 items and 3&nbsp;MB — which is exactly why the packs come pack-sized. Bulk import works on desktop only (Mac &amp; Windows) and hides behind an Experimental toggle — step 1 flips it on. <a href="https://docs.wisprflow.ai/articles/8955301725-how-do-i-bulk-import-for-dictionary-and-snippets">Official guide ↗</a></p>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:18px;align-items:stretch;">{steps_html}</div>
  </section>

  <section id="why" style="display:flex;flex-wrap:wrap;gap:48px 56px;align-items:center;padding:72px 0 24px;scroll-margin-top:24px;">
    <div style="display:flex;flex-direction:column;gap:22px;flex:1 1 420px;min-width:280px;">
      <h2 style="margin:0;font-family:'Young Serif',serif;font-weight:400;font-size:38px;line-height:1.2;text-wrap:pretty;">Medical dictation is incredible.<br><span style="color:{C["accent"]};">Until it isn't.</span></h2>
      <p style="margin:0;font-size:16.5px;line-height:1.75;color:{C["body"]};max-width:56ch;text-wrap:pretty;">You say <em>thoracentesis</em> and get <s style="color:{C["faint"]};">the raccoon thesis</s>. You say <em>celiac</em> and get <s style="color:{C["faint"]};">silly act</s>. Students and clinicians waste far too much time correcting perfectly legitimate medical words — words their software should simply know.</p>
      <p style="margin:0;font-size:16.5px;line-height:1.75;color:{C["body"]};max-width:56ch;text-wrap:pretty;">So we built one enormous dictionary of the words it <em>doesn't</em> know. Simple. Honest. Free.</p>
      <span class="hand" style="font-size:22px;color:{C["green"]};transform:rotate(-1deg);">— teach your computer to speak medicine</span>
    </div>
    <div style="position:relative;padding:10px;flex:1 1 320px;min-width:300px;max-width:420px;">
      <div style="position:absolute;inset:0;border:1.5px solid rgba(34,27,19,.7);border-radius:18px 225px 20px 255px / 255px 20px 225px 18px;"></div>
      <img class="breathe" src="assets/dr-m-laptop.png" alt="Dr. M building the wordbank at her laptop" style="width:100%;height:auto;display:block;">
      <span class="hand" style="position:absolute;bottom:-8px;left:12px;font-size:18px;color:{C["soft"]};transform:rotate(-2deg);">fueled by coffee &amp; curiosity</span>
    </div>
  </section>

  <section style="padding:56px 0 0;">
    <div style="display:flex;align-items:center;gap:16px;padding-bottom:26px;flex-wrap:wrap;">
      <h2 class="tag" style="transform:rotate(-1.2deg);">lovingly built</h2>
      <span class="hand" style="font-size:21px;color:{C["soft"]};">in a Williamsburg brownstone, between patients and naps</span>
    </div>
    <div style="display:flex;justify-content:center;align-items:center;gap:14px;">
      <img src="assets/brooklyn-banner.png" alt="Lovingly built in Williamsburg, Brooklyn — Dr. M's studio with the baby and dogs" style="max-width:100%;height:auto;border-radius:12px;">
    </div>
  </section>

  <section id="faq" style="padding:64px 0 0;max-width:780px;margin:0 auto;scroll-margin-top:24px;">
    <div style="display:flex;align-items:center;gap:16px;padding-bottom:20px;flex-wrap:wrap;">
      <h2 class="tag" style="transform:rotate(1.2deg);">fair questions</h2>
      <span class="hand" style="font-size:21px;color:{C["soft"]};">asked with varying frequency</span>
    </div>
    {faq_html}
  </section>

  <footer style="margin:72px 0 0;border-top:2px dashed rgba(34,27,19,.35);padding:28px 0 48px;">
    <div style="display:flex;flex-wrap:wrap;gap:24px 40px;align-items:flex-start;justify-content:space-between;">
      <div style="display:flex;align-items:center;gap:10px;">
        <img src="assets/staghorn-logo.png" alt="" style="height:22px;width:auto;">
        <span class="hand" style="font-size:20px;color:{C["green"]};">from the Staghorn Treasure Chest, with ♥</span>
      </div>
      <div style="display:flex;gap:8px 22px;flex-wrap:wrap;font-size:13px;font-weight:700;">
        <a href="{GITHUB}" style="text-decoration:none;">GitHub</a>
        <a href="{GITHUB}/issues" style="text-decoration:none;">Suggest a word</a>
        <a href="https://staghorn.ai" style="text-decoration:none;">Staghorn</a>
      </div>
    </div>
    <div style="margin-top:22px;font-size:11.5px;line-height:1.75;color:{C["soft"]};max-width:96ch;">
      <p style="margin:0 0 8px;"><strong style="color:{C["muted"]};">License.</strong> Dr. M's Super Duper Medical Wordbank © Staghorn, licensed under
        <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Free to use, share and adapt — including commercially — with credit.
        The underlying source terminologies are public-domain works of the U.S. federal government and are not covered by that license.</p>
      <p style="margin:0 0 8px;"><strong style="color:{C["muted"]};">Sources &amp; attribution.</strong>
        Built from <strong>MeSH®</strong> — courtesy of the U.S. National Library of Medicine;
        <strong>ICD-10-CM</strong> — U.S. Centers for Disease Control and Prevention (NCHS) and Centers for Medicare &amp; Medicaid Services;
        <strong>Drugs@FDA</strong> and <strong>openFDA</strong> (CC0 1.0) — U.S. Food and Drug Administration;
        <strong>CVX</strong> vaccine codes — U.S. CDC (NCIRD).
        This product reflects the source releases current at build time and may not reflect the most recent updates.</p>
      <p style="margin:0 0 8px;"><strong style="color:{C["muted"]};">No endorsement.</strong> Not endorsed by, and implying no endorsement from, NLM, CDC, CMS, FDA, Wispr Flow, or any other organization.
        Brand and trade names are trademarks of their respective owners and appear only as recognizable dictation terms.</p>
      <p style="margin:0;"><strong style="color:{C["muted"]};">Not medical advice.</strong> This is a vocabulary list for speech-recognition software — not a clinical reference. Don't use it to inform patient care.</p>
    </div>
  </footer>
</div>

<script id="data" type="application/json">{data}</script>
<script>
(function(){{
  var D = JSON.parse(document.getElementById('data').textContent);
  // ---- one random word -----------------------------------------------------
  var words = D.words, cur = -1, count = 0;
  var wbox = document.getElementById('wbox'), wcat = document.getElementById('wcat'),
      wsay = document.getElementById('wsay'), sc = document.getElementById('shufcount');
  function draw(i){{
    var w = words[i];
    var len = Math.max(6, w.t.length), boxW = Math.max(240, wbox.clientWidth || 480);
    var fs = Math.max(28, Math.min(76, Math.floor(boxW / (len * 0.62))));
    wbox.innerHTML = '';
    var s = document.createElement('span');
    s.textContent = w.t;
    s.style.cssText = "display:block;font-family:'Young Serif',serif;font-size:" + fs +
      "px;line-height:1.12;letter-spacing:-0.01em;white-space:" + (fs < 34 ? 'normal' : 'nowrap') +
      ";overflow-wrap:anywhere;color:{C["ink"]};animation:wordIn .5s cubic-bezier(.16,.84,.3,1) both;";
    wbox.appendChild(s);
    wcat.textContent = w.c; wsay.textContent = w.s;
  }}
  function pick(){{
    var i = Math.floor(Math.random() * words.length);
    if (i === cur && words.length > 1) i = (i + 1) % words.length;
    cur = i; draw(i);
  }}
  document.getElementById('shuf').addEventListener('click', function(){{
    pick(); count++;
    sc.textContent = 'shuffled ' + (count === 1 ? 'once' : count + ' times') + ' so far — the baby approves';
  }});
  pick();
  window.addEventListener('resize', function(){{ if (cur >= 0) draw(cur); }});

  // ---- specialty picker ----------------------------------------------------
  var specs = D.specialties, chips = document.getElementById('chips'),
      selName = document.getElementById('selname'), selJ = document.getElementById('seljourney'),
      selFiles = document.getElementById('selfiles'), sel = 0;
  function renderSel(){{
    var s = specs[sel];
    selName.textContent = s.name + ' pack';
    selJ.textContent = s.files.length + (s.files.length === 1 ? ' file · ' : ' files · ') +
      s.terms.toLocaleString() + ' words';
    selFiles.innerHTML = '';
    s.files.forEach(function(f){{
      var a = document.createElement('a');
      a.href = f.href; a.setAttribute('download', '');
      a.className = 'dl';
      a.style.cssText = 'display:flex;justify-content:space-between;align-items:center;gap:16px;' +
        'border-top:1.5px dashed rgba(34,27,19,.25);padding:10px 4px;text-decoration:none;color:{C["ink"]};';
      a.innerHTML = '<span style="font:600 13px ui-monospace,Menlo,monospace;">' + f.name + '</span>' +
        '<span style="display:flex;align-items:center;gap:14px;">' +
        '<span style="font:500 12px ui-monospace,Menlo,monospace;color:#a05a3a;">' +
        f.terms.toLocaleString() + ' words</span><span style="color:{C["accent"]};font-size:16px;">↓</span></span>';
      selFiles.appendChild(a);
    }});
    Array.prototype.forEach.call(chips.children, function(b, i){{
      b.setAttribute('aria-pressed', i === sel ? 'true' : 'false');
    }});
  }}
  specs.forEach(function(s, i){{
    var b = document.createElement('button');
    b.className = 'chip'; b.type = 'button';
    b.style.transform = 'rotate(' + ((i % 5) - 2) * 0.6 + 'deg)';
    b.innerHTML = s.name + ' <span style="font-weight:700;opacity:.6;font-size:11px;">· ' +
      s.files.length + '</span>';
    b.addEventListener('click', function(){{ sel = i; renderSel(); }});
    chips.appendChild(b);
  }});
  renderSel();
}})();
</script>
</body>
</html>
"""


def main() -> None:
    if not (PACKS / "packs.json").exists():
        sys.exit("packs.json missing — run pipeline/build_packs.py first.")
    d = gather()
    SITE.mkdir(parents=True, exist_ok=True)
    (SITE / "index.html").write_text(render(d), encoding="utf-8")

    # copy the downloadable payload next to the page
    shutil.rmtree(SITE / "packs", ignore_errors=True)
    shutil.copytree(PACKS, SITE / "packs", ignore=shutil.ignore_patterns("packs.json", "manifest.csv"))
    (SITE / "packs" / "wordbank-all-packs.zip").write_bytes((MASTER / "wordbank-all-packs.zip").read_bytes())
    (SITE / "master").mkdir(exist_ok=True)
    for f in ("wordbank-complete.txt", "wordbank-complete.json", "medical-wordbank-master.csv"):
        shutil.copy2(MASTER / f, SITE / "master" / f)

    # Emit the folder README as part of the build. It must live in site/ because
    # deploying is `rsync --delete site/ -> treasure/<slug>/` — a README that only
    # existed in the staghorn.ai repo would be deleted on the next deploy.
    readme = ROOT / "site_README.md"
    if readme.exists():
        shutil.copy2(readme, SITE / "README.md")

    n = len(list((SITE / "packs").rglob("*.csv")))
    print(f"  site/index.html   ({(SITE / 'index.html').stat().st_size // 1024} KB)")
    print(f"  site/packs/       ({n} CSVs + zip)")
    print(f"  site/master/      (txt, json, master csv)")
    print(f"  {d['total']:,} terms · {len(d['specialties'])} specialties · {len(d['words'])} showcase words")


if __name__ == "__main__":
    main()
