#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AIルール台帳（ai-rules-lod）を作る。

src/calls.csv（台帳の原本）と src/history.csv（定めの変化の記録）を読み、
data/ vocab/ call/ org/ index.html を作り直す。Python 3.8 以上、標準ライブラリだけで動く。

    python3 build.py                      # 既定の公開場所で作る
    AIRL_BASE=https://example.org/airl/ python3 build.py   # 別の場所に置くとき
"""
import csv
import datetime as dt
import html
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent
BASE = os.environ.get("AIRL_BASE", "https://hidetohiranuma.github.io/ai-rules-lod/")
if not BASE.endswith("/"):
    BASE += "/"
VERSION = "0.1.1"
ISSUED = "2026-12-09"
MODIFIED = os.environ.get("AIRL_MODIFIED", "2026-12-14")
CREATOR = os.environ.get("AIRL_CREATOR", "AIルール台帳 編集")
LICENSE = "https://creativecommons.org/licenses/by/4.0/"

VOCAB = BASE + "vocab#"
ONTOLOGY = BASE + "vocab"
DATASET = BASE + "#dataset"

NS = {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "dcterms": "http://purl.org/dc/terms/",
    "dcat": "http://www.w3.org/ns/dcat#",
    "void": "http://rdfs.org/ns/void#",
    "schema": "https://schema.org/",
    "freq": "http://purl.org/cld/freq/",
    "wd": "http://www.wikidata.org/entity/",
    "airl": VOCAB,
}

# ---------------------------------------------------------------- 語彙
# (記号, 英名, 日本語の名前, 英語の名前, 日本語の定義, 英語の定義, 色)
LEVELS = [
    ("L0", "Banned", "全面禁止", "Banned",
     "生成AIの使用を、作品のどの部分でも認めない。",
     "Generative AI may not be used for any part of the work.", "#b42318"),
    ("L1", "OutputBanned", "生成物の使用禁止", "AI output banned",
     "AIが出力した文章・画像などを作品に使うことを認めない。出力を使わない利用（アイデア出しなど）の扱いは定めていない。",
     "AI-generated text, images, etc. may not be used in the work; uses that leave no output in the work are not addressed.", "#c4320a"),
    ("L2", "AssistOnly", "補助のみ可", "Assistive use only",
     "アイデア出しや構成の相談など、創作の補助としてだけ使ってよい。",
     "AI may be used only to assist the creative process (ideas, structure), not to produce the work.", "#b54708"),
    ("L3", "NotMainPart", "主要部分は不可", "Not as a main component",
     "生成物を作品の主要な構成要素にすることを認めない。",
     "AI output may not be a main component of the work.", "#8a6a00"),
    ("L4", "AllowedWithDisclosure", "申告すれば可", "Allowed with disclosure",
     "使ってよいが、タグや略歴欄などで使い方を申告する。",
     "AI may be used if the use is declared (tags, author notes, etc.).", "#2e7d4f"),
    ("L5", "Allowed", "制限なし", "Allowed",
     "生成AIの使用に制限がないと明記している。",
     "The rules state that there is no restriction on the use of generative AI.", "#1f6fb2"),
    ("L6", "Required", "AIが条件", "AI required",
     "生成AIを使った作品だけが対象。",
     "Only works made with generative AI are eligible.", "#6941c6"),
    ("LN", "NotStated", "定めなし", "Not stated",
     "要項に生成AIについての定めがない。",
     "The rules say nothing about generative AI.", "#667085"),
]
LEVEL = {l[0]: l for l in LEVELS}
LEVEL_RANK = {"L0": 0, "L1": 1, "L2": 2, "L3": 3, "L4": 4, "L5": 5, "L6": 6}

SCOPES = [
    ("text", "文章", "Text"), ("image", "画像", "Images"), ("video", "映像", "Video"),
    ("audio", "音", "Audio"), ("all", "すべて", "All media"),
]
SCOPE = {s[0]: s for s in SCOPES}

FIELDS = [
    ("novel", "小説", "Fiction"), ("script", "脚本", "Scripts"),
    ("shortverse", "俳句・川柳・短歌・標語", "Short verse and slogans"),
    ("illustration", "イラスト・キャラクター", "Illustration and characters"),
    ("logo", "ロゴ・マーク", "Logos and marks"), ("poster", "ポスター・広告", "Posters and advertising"),
    ("design", "デザイン", "Design"), ("picturebook", "絵本", "Picture books"),
    ("video", "映像", "Video"), ("data", "データ", "Data"), ("business", "事業・ピッチ", "Business and pitches"),
]
FIELD = {f[0]: f for f in FIELDS}

SOURCE_TYPES = [
    ("official", "主催者の公式ページ", "Organizer's official page",
     "主催者が出している要項・ページを直接読んだ。", "Read directly on the organizer's own page."),
    ("listing", "掲載サイト", "Listing site",
     "要項を写して載せている公募の掲載サイトで読んだ。", "Read on a contest listing site that reproduces the rules."),
]
SOURCE_TYPE = {s[0]: s for s in SOURCE_TYPES}

RELATIONS = {"isPartOf": "dcterms:isPartOf", "about": "schema:about", "location": "schema:location"}


def level_iri(code):
    return VOCAB + code


def scope_iri(code):
    return VOCAB + "scope-" + code


def field_iri(code):
    return VOCAB + "field-" + code


def stype_iri(code):
    return VOCAB + "source-" + code


def call_iri(cid):
    return BASE + "call/" + cid


def org_iri(slug):
    return BASE + "org#" + slug


# ---------------------------------------------------------------- 原本を読む
def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def check(rows, history):
    errs = []
    ids = set()
    date_re = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    for r in rows:
        cid = r["id"]
        if not re.match(r"^c\d{3,}$", cid):
            errs.append(f"{cid}: id は c001 の形")
        if cid in ids:
            errs.append(f"{cid}: id が重なっている")
        ids.add(cid)
        if r["level"] not in LEVEL:
            errs.append(f"{cid}: 区分 {r['level']} がない")
        if r["level"] != "LN" and r["scope"] not in SCOPE:
            errs.append(f"{cid}: 対象（scope）がない")
        for fcode in r["fields"].split():
            if fcode not in FIELD:
                errs.append(f"{cid}: 分野 {fcode} がない")
        for k in ("deadline", "checked_on"):
            if r[k] and not date_re.match(r[k]):
                errs.append(f"{cid}: {k} は YYYY-MM-DD")
            if r[k]:
                dt.date.fromisoformat(r[k])
        if not r["checked_on"]:
            errs.append(f"{cid}: 確認日がない")
        if r["source_type"] not in SOURCE_TYPE:
            errs.append(f"{cid}: 出典の種類 {r['source_type']}")
        for k in ("url", "source"):
            if not r[k].startswith(("http://", "https://")):
                errs.append(f"{cid}: {k} が URL ではない")
        for q in (r["organizer_wikidata"].split() + r["related_wikidata"].split()):
            if not re.match(r"^Q\d+$", q):
                errs.append(f"{cid}: Wikidata の番号 {q}")
        if r["related_wikidata"] and r["related_relation"] not in RELATIONS:
            errs.append(f"{cid}: 関係 {r['related_relation']}")
        if not r["summary"]:
            errs.append(f"{cid}: 要約がない")
        if r["personal_clause"] not in ("yes", ""):
            errs.append(f"{cid}: personal_clause は yes か空")
    for h in history:
        if h["call_id"] not in ids:
            errs.append(f"history: {h['call_id']} が台帳にない")
        for k in ("from_level", "to_level"):
            if h[k] not in LEVEL:
                errs.append(f"history: {h['call_id']} の {k}")
        dt.date.fromisoformat(h["changed_on"])
    if errs:
        sys.exit("台帳の誤り:\n  " + "\n  ".join(errs))


# ---------------------------------------------------------------- RDF の組み立て
class Graph:
    """主語ごとに (述語, 目的語) を並べるだけの小さなグラフ。目的語は
    ("iri", 値) か ("lit", 値, 言語) か ("typed", 値, データ型)。"""

    def __init__(self):
        self.subjects = {}
        self.order = []

    def add(self, s, p, o):
        p = expand(p)
        if s not in self.subjects:
            self.subjects[s] = []
            self.order.append(s)
        if (p, o) not in self.subjects[s]:
            self.subjects[s].append((p, o))

    def iri(self, s, p, o):
        self.add(s, p, ("iri", expand(o)))

    def lit(self, s, p, v, lang=None):
        if v != "":
            self.add(s, p, ("lit", v, lang))

    def typed(self, s, p, v, dtype):
        if v != "":
            self.add(s, p, ("typed", v, expand(dtype)))

    def count(self):
        return sum(len(v) for v in self.subjects.values())


def expand(term):
    if term.startswith(("http://", "https://")):
        return term
    pre, _, local = term.partition(":")
    return NS[pre] + local


def build_vocab():
    g = Graph()
    o = ONTOLOGY
    g.iri(o, "rdf:type", "owl:Ontology")
    g.lit(o, "dcterms:title", "AIルール台帳の語彙", "ja")
    g.lit(o, "dcterms:title", "AI Rules Ledger vocabulary", "en")
    g.lit(o, "dcterms:description",
          "公募・コンテストの要項にある生成AIの定めを記録するためのクラス・プロパティと、区分の概念体系。", "ja")
    g.lit(o, "dcterms:description",
          "Classes, properties and concept schemes for recording what the rules of open calls and contests say about generative AI.", "en")
    g.iri(o, "dcterms:license", LICENSE)
    g.typed(o, "dcterms:issued", ISSUED, "xsd:date")
    g.typed(o, "dcterms:modified", MODIFIED, "xsd:date")
    g.lit(o, "owl:versionInfo", VERSION)

    def cls(local, ja, en, cja, cen, sub=None):
        s = VOCAB + local
        g.iri(s, "rdf:type", "owl:Class")
        g.iri(s, "rdfs:isDefinedBy", o)
        g.lit(s, "rdfs:label", ja, "ja")
        g.lit(s, "rdfs:label", en, "en")
        g.lit(s, "rdfs:comment", cja, "ja")
        g.lit(s, "rdfs:comment", cen, "en")
        if sub:
            g.iri(s, "rdfs:subClassOf", sub)

    def prop(local, kind, ja, en, cja, cen, rng=None, sub=None, dom="airl:OpenCall"):
        s = VOCAB + local
        g.iri(s, "rdf:type", kind)
        g.iri(s, "rdfs:isDefinedBy", o)
        g.lit(s, "rdfs:label", ja, "ja")
        g.lit(s, "rdfs:label", en, "en")
        g.lit(s, "rdfs:comment", cja, "ja")
        g.lit(s, "rdfs:comment", cen, "en")
        if dom:
            g.iri(s, "rdfs:domain", dom)
        if rng:
            g.iri(s, "rdfs:range", rng)
        if sub:
            g.iri(s, "rdfs:subPropertyOf", sub)

    cls("OpenCall", "公募", "Open call",
        "作品やアイデアを募る1回分の公募・コンテスト・賞。", "One edition of a call for entries, contest or award.",
        sub="schema:Event")
    cls("PolicyChange", "定めの変化", "Policy change",
        "ある公募の生成AIの区分が、確認し直したときに変わったことの記録。",
        "A record that the AI-policy level of a call changed between two checks.")
    OP, DP = "owl:ObjectProperty", "owl:DatatypeProperty"
    prop("aiPolicy", OP, "生成AIの区分", "AI policy level",
         "要項にある生成AIの定めを、8つの区分のどれにあたるかで示す。", "The level that the call's rules on generative AI fall into.",
         rng="skos:Concept")
    prop("aiScope", OP, "定めの対象", "AI policy scope",
         "定めがかかるもの（文章・画像・映像・音・すべて）。", "What the rule covers (text, images, video, audio, all).",
         rng="skos:Concept")
    prop("field", OP, "分野", "Field", "公募の分野。", "The field of the call.", rng="skos:Concept")
    prop("policySummary", DP, "定めの要約", "Policy summary",
         "生成AIの定めを、記録した人が短くまとめた文。", "A short summary of the AI rule written by the editor.",
         rng="rdf:langString")
    prop("policyQuote", DP, "要項の原文", "Policy quote",
         "要項から生成AIの定めをそのまま短く引用した文。", "A short verbatim quotation of the AI rule from the call's rules.",
         rng="rdf:langString")
    prop("personalCreationClause", DP, "本人の創作の定め", "Personal-creation clause",
         "本人が創作した作品であること、本人が記入・入力することなどを求める文があるか。",
         "Whether the rules require the work to be the entrant's own creation or to be entered by the entrant.",
         rng="xsd:boolean")
    prop("personalCreationQuote", DP, "本人の創作の原文", "Personal-creation quote",
         "本人の創作などを求める文の引用。", "A verbatim quotation of the personal-creation clause.", rng="rdf:langString")
    prop("entryDeadline", DP, "締切", "Entry deadline",
         "応募の締切日（日本時間。ほかの時間帯のときは注記に書く）。", "The last day for entries (JST unless noted).",
         rng="xsd:date", sub="schema:endDate")
    prop("sourceType", OP, "出典の種類", "Source type",
         "要項を読んだ場所の種類（公式ページか、掲載サイトか）。", "Where the rules were read (official page or listing site).",
         rng="skos:Concept")
    prop("checkedOn", DP, "確認日", "Checked on",
         "記録した人が出典で定めを確かめた日。", "The day the editor checked the rule at the source.", rng="xsd:date",
         dom=None)
    prop("call", OP, "対象の公募", "Call", "定めの変化が起きた公募。", "The call whose policy changed.",
         rng="airl:OpenCall", dom="airl:PolicyChange")
    prop("fromPolicy", OP, "前の区分", "From policy", "変わる前の区分。", "The level before the change.",
         rng="skos:Concept", dom="airl:PolicyChange")
    prop("toPolicy", OP, "後の区分", "To policy", "変わった後の区分。", "The level after the change.",
         rng="skos:Concept", dom="airl:PolicyChange")
    prop("changedOn", DP, "変化を確かめた日", "Changed on", "変化を確かめた日。", "The day the change was found.",
         rng="xsd:date", dom="airl:PolicyChange")

    def scheme(local, ja, en, cja, cen):
        s = VOCAB + local
        g.iri(s, "rdf:type", "skos:ConceptScheme")
        g.iri(s, "rdfs:isDefinedBy", o)
        g.lit(s, "skos:prefLabel", ja, "ja")
        g.lit(s, "skos:prefLabel", en, "en")
        g.lit(s, "skos:definition", cja, "ja")
        g.lit(s, "skos:definition", cen, "en")
        return s

    sch = scheme("AIPolicyScheme", "生成AIの区分", "AI policy levels",
                 "要項の生成AIの定めを、全面禁止からAIが条件までの7段階と「定めなし」の8つに分ける。",
                 "Seven levels from 'banned' to 'AI required', plus 'not stated'.")
    for code, en_local, ja, en, dja, den, color in LEVELS:
        s = level_iri(code)
        g.iri(s, "rdf:type", "skos:Concept")
        g.iri(s, "skos:inScheme", sch)
        g.lit(s, "skos:notation", code)
        g.lit(s, "skos:prefLabel", ja, "ja")
        g.lit(s, "skos:prefLabel", en, "en")
        g.lit(s, "skos:altLabel", en_local, "en")
        g.lit(s, "skos:definition", dja, "ja")
        g.lit(s, "skos:definition", den, "en")
        if code in LEVEL_RANK:
            g.typed(s, "schema:position", str(LEVEL_RANK[code]), "xsd:integer")
            g.iri(sch, "skos:hasTopConcept", s)
        else:
            g.iri(sch, "skos:hasTopConcept", s)
    order = [c for c in LEVEL_RANK]
    for a, b in zip(order, order[1:]):
        g.iri(level_iri(a), "skos:related", level_iri(b))

    sch = scheme("ScopeScheme", "定めの対象", "Policy scope", "定めがかかるもの。", "What a rule covers.")
    for code, ja, en in SCOPES:
        s = scope_iri(code)
        g.iri(s, "rdf:type", "skos:Concept")
        g.iri(s, "skos:inScheme", sch)
        g.iri(sch, "skos:hasTopConcept", s)
        g.lit(s, "skos:notation", code)
        g.lit(s, "skos:prefLabel", ja, "ja")
        g.lit(s, "skos:prefLabel", en, "en")

    sch = scheme("FieldScheme", "分野", "Fields", "公募の分野。", "Fields of open calls.")
    for code, ja, en in FIELDS:
        s = field_iri(code)
        g.iri(s, "rdf:type", "skos:Concept")
        g.iri(s, "skos:inScheme", sch)
        g.iri(sch, "skos:hasTopConcept", s)
        g.lit(s, "skos:notation", code)
        g.lit(s, "skos:prefLabel", ja, "ja")
        g.lit(s, "skos:prefLabel", en, "en")

    sch = scheme("SourceTypeScheme", "出典の種類", "Source types", "要項を読んだ場所の種類。", "Where the rules were read.")
    for code, ja, en, dja, den in SOURCE_TYPES:
        s = stype_iri(code)
        g.iri(s, "rdf:type", "skos:Concept")
        g.iri(s, "skos:inScheme", sch)
        g.iri(sch, "skos:hasTopConcept", s)
        g.lit(s, "skos:notation", code)
        g.lit(s, "skos:prefLabel", ja, "ja")
        g.lit(s, "skos:prefLabel", en, "en")
        g.lit(s, "skos:definition", dja, "ja")
        g.lit(s, "skos:definition", den, "en")
    return g


def build_data(rows, history):
    g = Graph()
    d = DATASET
    g.iri(d, "rdf:type", "dcat:Dataset")
    g.iri(d, "rdf:type", "void:Dataset")
    g.lit(d, "dcterms:title", "AIルール台帳 — 公募・コンテストの生成AIの定め", "ja")
    g.lit(d, "dcterms:title", "AI Rules Ledger — generative-AI rules of Japanese open calls", "en")
    g.lit(d, "dcterms:description",
          "日本の公募・コンテスト・賞の要項にある生成AIの定めを、要項の原文・出典URL・確認日つきで8つの区分に整理したデータ。"
          "主催者と賞は Wikidata につなぎ、毎月確かめ直して定めの変化も記録する。", "ja")
    g.lit(d, "dcterms:description",
          "What the rules of Japanese open calls, contests and awards say about generative AI, sorted into eight levels, "
          "with a verbatim quote, source URL and check date for each. Organizers and awards are linked to Wikidata; "
          "the ledger is re-checked monthly and policy changes are recorded.", "en")
    for kw in ("生成AI", "公募", "コンテスト", "応募要項", "generative AI", "open call", "contest rules"):
        g.lit(d, "dcat:keyword", kw, "en" if kw.isascii() else "ja")
    g.iri(d, "dcterms:license", LICENSE)
    g.lit(d, "dcterms:creator", CREATOR, "ja")
    g.typed(d, "dcterms:issued", ISSUED, "xsd:date")
    g.typed(d, "dcterms:modified", MODIFIED, "xsd:date")
    g.lit(d, "dcat:version", VERSION)
    g.iri(d, "dcterms:accrualPeriodicity", "freq:monthly")
    g.iri(d, "dcterms:language", "http://id.loc.gov/vocabulary/iso639-1/ja")
    g.iri(d, "dcterms:conformsTo", ONTOLOGY)
    g.iri(d, "dcat:landingPage", BASE)
    g.iri(d, "void:vocabulary", ONTOLOGY)
    g.typed(d, "void:entities", str(len(rows)), "xsd:integer")
    for path, mt, title in (("data/calls.ttl", "text/turtle", "Turtle"),
                            ("data/calls.jsonld", "application/ld+json", "JSON-LD"),
                            ("data/calls.csv", "text/csv", "CSV")):
        dist = BASE + path
        g.iri(d, "dcat:distribution", dist)
        g.iri(dist, "rdf:type", "dcat:Distribution")
        g.lit(dist, "dcterms:title", title)
        g.iri(dist, "dcat:downloadURL", dist)
        g.iri(dist, "dcat:mediaType", "https://www.iana.org/assignments/media-types/" + mt)
        g.iri(dist, "dcterms:license", LICENSE)
        if path.endswith(".ttl"):
            g.iri(d, "void:dataDump", dist)

    orgs = {}
    for r in rows:
        s = call_iri(r["id"])
        g.iri(s, "rdf:type", "airl:OpenCall")
        g.iri(s, "rdf:type", "schema:Event")
        g.lit(s, "schema:name", r["name"], "ja")
        g.lit(s, "rdfs:label", r["name"], "ja")
        g.lit(s, "schema:identifier", r["id"])
        o = org_iri(r["organizer_slug"])
        g.iri(s, "schema:organizer", o)
        orgs.setdefault(r["organizer_slug"], r)
        g.iri(s, "schema:url", r["url"])
        if r["deadline"]:
            g.typed(s, "airl:entryDeadline", r["deadline"], "xsd:date")
        for fcode in r["fields"].split():
            g.iri(s, "airl:field", field_iri(fcode))
        g.iri(s, "airl:aiPolicy", level_iri(r["level"]))
        if r["scope"]:
            g.iri(s, "airl:aiScope", scope_iri(r["scope"]))
        g.lit(s, "airl:policySummary", r["summary"], "ja")
        g.lit(s, "airl:policyQuote", r["quote"], "ja")
        g.typed(s, "airl:personalCreationClause", "true" if r["personal_clause"] == "yes" else "false", "xsd:boolean")
        g.lit(s, "airl:personalCreationQuote", r["personal_quote"], "ja")
        g.iri(s, "dcterms:source", r["source"])
        g.iri(s, "airl:sourceType", stype_iri(r["source_type"]))
        g.typed(s, "airl:checkedOn", r["checked_on"], "xsd:date")
        for q in r["related_wikidata"].split():
            g.iri(s, RELATIONS[r["related_relation"]], "wd:" + q)
        g.lit(s, "rdfs:comment", r["note"], "ja")
        g.iri(s, "void:inDataset", d)
    for slug, r in orgs.items():
        o = org_iri(slug)
        g.iri(o, "rdf:type", "schema:Organization")
        g.lit(o, "schema:name", r["organizer"], "ja")
        g.lit(o, "rdfs:label", r["organizer"], "ja")
        for q in r["organizer_wikidata"].split():
            g.iri(o, "owl:sameAs", "wd:" + q)
    for h in history:
        s = call_iri(h["call_id"]) + "#change-" + h["changed_on"]
        g.iri(s, "rdf:type", "airl:PolicyChange")
        g.iri(s, "airl:call", call_iri(h["call_id"]))
        g.iri(s, "airl:fromPolicy", level_iri(h["from_level"]))
        g.iri(s, "airl:toPolicy", level_iri(h["to_level"]))
        g.typed(s, "airl:changedOn", h["changed_on"], "xsd:date")
        g.lit(s, "rdfs:comment", h["note"], "ja")
    return g


# ---------------------------------------------------------------- 書き出し
def ttl_esc(v):
    return (v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r"))


def qname(iri, prefixes):
    for p in prefixes:
        ns = NS[p]
        if iri.startswith(ns):
            local = iri[len(ns):]
            if re.match(r"^[A-Za-z_][A-Za-z0-9_-]*$", local) or (re.match(r"^[A-Za-z0-9_][A-Za-z0-9_-]*$", local) and p == "wd"):
                return f"{p}:{local}"
    return f"<{iri}>"


def to_turtle(g, prefixes, header):
    out = [f"# {line}" for line in header] + [""]
    for p in prefixes:
        out.append(f"@prefix {p}: <{NS[p]}> .")
    out.append("")
    for s in g.order:
        po = g.subjects[s]
        lines = []
        for p, o in po:
            ps = "a" if p == NS["rdf"] + "type" else qname(p, prefixes)
            if o[0] == "iri":
                os_ = qname(o[1], prefixes)
            elif o[0] == "lit":
                os_ = f'"{ttl_esc(o[1])}"' + (f"@{o[2]}" if o[2] else "")
            else:
                os_ = f'"{ttl_esc(o[1])}"^^{qname(o[2], prefixes)}'
            lines.append(f"    {ps} {os_}")
        out.append(qname(s, prefixes))
        out.append(" ;\n".join(lines) + " .")
        out.append("")
    return "\n".join(out)


def to_jsonld(g, prefixes):
    ctx = {p: NS[p] for p in prefixes}
    graph = []
    for s in g.order:
        node = {"@id": s}
        for p, o in g.subjects[s]:
            if p == NS["rdf"] + "type":
                node.setdefault("@type", []).append(compact(o[1], prefixes))
                continue
            key = compact(p, prefixes)
            if o[0] == "iri":
                val = {"@id": o[1]}
            elif o[0] == "lit":
                val = {"@value": o[1], "@language": o[2]} if o[2] else {"@value": o[1]}
            else:
                val = {"@value": o[1], "@type": compact(o[2], prefixes)}
            node.setdefault(key, []).append(val)
        for k, v in list(node.items()):
            if isinstance(v, list) and len(v) == 1:
                node[k] = v[0]
        graph.append(node)
    return {"@context": ctx, "@graph": graph}


def compact(iri, prefixes):
    for p in prefixes:
        if iri.startswith(NS[p]):
            return f"{p}:{iri[len(NS[p]):]}"
    return iri


def write(path, text):
    path = ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- HTML
CSS = """
:root{--bg:#f7f5f0;--paper:#fffdf8;--ink:#1d1b16;--muted:#5d5a52;--line:#d9d4c7;--accent:#1f4e79;--chip:#ece8de;color-scheme:light}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#15140f;--paper:#1e1c17;--ink:#ece8de;--muted:#a8a395;--line:#3a3730;--accent:#8cb8e6;--chip:#2a2822;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#15140f;--paper:#1e1c17;--ink:#ece8de;--muted:#a8a395;--line:#3a3730;--accent:#8cb8e6;--chip:#2a2822;color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.75 "Hiragino Sans","Noto Sans JP","Yu Gothic UI","Yu Gothic",system-ui,sans-serif;font-feature-settings:"palt"}
.wrap{max-width:980px;margin:0 auto;padding-block:28px 64px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}
a{color:var(--accent)}
h1{font-size:clamp(28px,5vw,42px);line-height:1.25;margin:.2em 0 .1em;letter-spacing:.02em;text-wrap:balance}
h2{font-size:20px;margin:2.2em 0 .6em;padding-bottom:.3em;border-bottom:1px solid var(--line)}
.kicker{font-size:13px;color:var(--muted);letter-spacing:.08em}
.lead{font-size:17px;max-width:44em}
.meta{color:var(--muted);font-size:13px}
.badge{display:inline-block;color:#fff;border-radius:4px;padding:1px 8px;font-size:12.5px;font-weight:700;white-space:nowrap;vertical-align:middle}
.bar{display:flex;height:30px;border-radius:6px;overflow:hidden;margin:14px 0 6px;border:1px solid var(--line)}
.bar span{display:flex;align-items:center;justify-content:center;color:#fff;font-size:12px;font-weight:700;min-width:0}
.legend{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:10px}
.legend div{background:var(--paper);border:1px solid var(--line);border-radius:8px;padding:10px 12px;font-size:13.5px;min-width:0}
.filters{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:12px 0 18px}
.chip{border:1px solid var(--line);background:var(--chip);color:var(--ink);border-radius:999px;padding:4px 12px;font:inherit;font-size:13px;cursor:pointer}
.chip[aria-pressed="true"]{color:#fff;border-color:transparent}
input[type=search],select{font:inherit;font-size:14px;padding:6px 10px;border:1px solid var(--line);border-radius:6px;background:var(--paper);color:var(--ink);max-width:100%}
.list{display:grid;gap:12px}
.card{background:var(--paper);border:1px solid var(--line);border-left:6px solid var(--lv,#999);border-radius:8px;padding:14px 16px;min-width:0}
.card h3{margin:.15em 0 .2em;font-size:17px;line-height:1.45}
.card h3 a{color:inherit;text-decoration:none}
.card h3 a:hover{text-decoration:underline}
.card .row{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:13px;color:var(--muted)}
blockquote{margin:.6em 0;padding:.4em .9em;border-left:3px solid var(--line);color:var(--ink);font-size:14px;background:var(--chip);border-radius:0 6px 6px 0}
blockquote cite{display:block;font-style:normal;font-size:12px;color:var(--muted);margin-top:.2em}
.files{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:10px}
.files a{display:block;background:var(--paper);border:1px solid var(--line);border-radius:8px;padding:10px 12px;text-decoration:none;color:var(--ink)}
.files b{display:block;color:var(--accent)}
dl.props{display:grid;grid-template-columns:minmax(7em,max-content) 1fr;gap:6px 16px;background:var(--paper);border:1px solid var(--line);border-radius:8px;padding:14px 16px}
dl.props dt{color:var(--muted);font-size:13px}
dl.props dd{margin:0;min-width:0;overflow-wrap:anywhere}
code{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.9em;overflow-wrap:anywhere}
pre{background:var(--paper);border:1px solid var(--line);border-radius:8px;padding:12px;overflow-x:auto;font-size:13px}
footer{margin-top:48px;padding-top:16px;border-top:1px solid var(--line);color:var(--muted);font-size:13px}
@media (max-width:520px){dl.props{grid-template-columns:1fr}dl.props dt{margin-top:6px}}
"""


def page(title, body, rel, jsonld=None, desc=""):
    e = html.escape
    ld = ""
    if jsonld is not None:
        ld = '<script type="application/ld+json">' + json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/") + "</script>"
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="alternate" type="text/turtle" href="{rel}data/calls.ttl">
<link rel="alternate" type="application/ld+json" href="{rel}data/calls.jsonld">
<style>{CSS}</style>
{ld}
</head>
<body>
<div class="wrap">
{body}
<footer>
<p>AIルール台帳 v{VERSION}（{MODIFIED} 更新）・<a href="{LICENSE}">CC BY 4.0</a>。引用した要項の文は、各主催者の要項からの短い引用です。応募の前には、かならず各公募の公式の要項を確かめてください。</p>
<p><a href="{rel}">一覧</a> ・ <a href="{rel}vocab/">語彙</a> ・ <a href="{rel}org/">主催者</a> ・ <a href="{rel}data/calls.ttl">Turtle</a> ・ <a href="{rel}data/calls.jsonld">JSON-LD</a> ・ <a href="{rel}data/calls.csv">CSV</a> ・ <a href="{rel}sparql/examples.rq">SPARQL の例</a></p>
</footer>
</div>
</body>
</html>
"""


def badge(code):
    c = LEVEL[code]
    return f'<span class="badge" style="background:{c[6]}">{code} {html.escape(c[2])}</span>'


def wd_link(q):
    return f'<a href="https://www.wikidata.org/wiki/{q}">wd:{q}</a>'


def node_jsonld(g, subjects, prefixes):
    sub = Graph()
    for s in subjects:
        for p, o in g.subjects.get(s, []):
            sub.add(s, p, o)
    return to_jsonld(sub, prefixes)


def build_html(rows, history, data, prefixes):
    e = html.escape
    counts = {c[0]: 0 for c in LEVELS}
    for r in rows:
        counts[r["level"]] += 1
    n = len(rows)
    bar = "".join(
        f'<span style="background:{LEVEL[c][6]};flex:{counts[c]}" title="{c} {e(LEVEL[c][2])}：{counts[c]}件">{counts[c]}</span>'
        for c in counts if counts[c])
    legend = "".join(
        f'<div>{badge(c[0])}<br>{e(c[4])}<br><span class="meta">{counts[c[0]]}件</span></div>' for c in LEVELS)
    js_rows = []
    for r in rows:
        js_rows.append({
            "id": r["id"], "name": r["name"], "org": r["organizer"], "deadline": r["deadline"],
            "level": r["level"], "scope": SCOPE[r["scope"]][1] if r["scope"] else "",
            "fields": r["fields"].split(), "summary": r["summary"], "quote": r["quote"],
            "personal": r["personal_clause"] == "yes", "url": r["url"], "source": r["source"],
            "stype": SOURCE_TYPE[r["source_type"]][1], "checked": r["checked_on"],
        })
    levels_js = {c[0]: {"label": c[2], "color": c[6]} for c in LEVELS}
    fields_js = {f[0]: f[1] for f in FIELDS}
    field_opts = "".join(f'<option value="{f[0]}">{e(f[1])}</option>' for f in FIELDS
                         if any(f[0] in r["fields"].split() for r in rows))
    personal_n = sum(1 for r in rows if r["personal_clause"] == "yes")
    ln_personal = sum(1 for r in rows if r["personal_clause"] == "yes" and r["level"] == "LN")
    restrict = sum(1 for r in rows if r["level"] in ("L0", "L1", "L2", "L3"))
    allow = sum(1 for r in rows if r["level"] in ("L4", "L5", "L6"))
    dataset_ld = node_jsonld(data, [DATASET], prefixes)
    body = f"""
<p class="kicker">AI RULES LEDGER ・ 公募の生成AIの定め ・ Linked Open Data</p>
<h1>その公募、AIを使っていいの？</h1>
<p class="lead"><b>AIルール台帳</b>は、日本の公募・コンテスト・賞の要項にある「生成AIの定め」を、<b>要項の原文・出典URL・確認日</b>つきで8つの区分に整理したオープンデータです。主催者と賞は Wikidata につなぎ、毎月確かめ直して、定めが変わったらその変化も記録します。</p>
<p class="meta">v{VERSION}・{n}件・最終更新 {MODIFIED}・ライセンス CC BY 4.0</p>

<h2>いま記録している {n} 件の内訳</h2>
<div class="bar" role="img" aria-label="区分ごとの件数">{bar}</div>
<p class="meta">何らかの制限がある {restrict} 件、使ってよい（申告・条件つきを含む）{allow} 件、定めなし {counts['LN']} 件。定めなしのうち {ln_personal} 件は「本人が創作」「本人が入力」を求める文だけがあり、AIの扱いは読む人の解釈にゆだねられています。</p>

<h2>一覧</h2>
<div class="filters" id="chips" aria-label="区分で絞りこむ"></div>
<div class="filters">
<input type="search" id="q" placeholder="名前・主催者・原文で探す" aria-label="検索">
<select id="field" aria-label="分野"><option value="">すべての分野</option>{field_opts}</select>
<label class="meta"><input type="checkbox" id="open" checked> 締切が過ぎたものを隠す</label>
<span class="meta" id="count"></span>
</div>
<div class="list" id="list"></div>
<noscript><p>一覧の表示には JavaScript を使います。データは <a href="data/calls.csv">CSV</a> でも読めます。</p></noscript>

<h2>8つの区分</h2>
<div class="legend">{legend}</div>
<p class="meta">区分は <a href="vocab/">SKOS の概念体系</a>（<code>airl:AIPolicyScheme</code>）として公開しています。迷う書き方の要項は、引用した原文で判断できるように残しています。「本人の創作」を求める文は、AIの区分とは別の項目（<code>airl:personalCreationClause</code>）に記録しています（{personal_n}件）。</p>

<h2>データを使う</h2>
<div class="files">
<a href="data/calls.ttl"><b>Turtle</b>data/calls.ttl</a>
<a href="data/calls.jsonld"><b>JSON-LD</b>data/calls.jsonld</a>
<a href="data/calls.csv"><b>CSV（Excel 可）</b>data/calls.csv</a>
<a href="vocab/airl.ttl"><b>語彙</b>vocab/airl.ttl（RDFS・SKOS）</a>
<a href="sparql/examples.rq"><b>SPARQL の例</b>sparql/examples.rq</a>
<a href="org/"><b>主催者</b>Wikidata とのつながり</a>
</div>
<p>1件ごとに IRI（例：<code>{e(call_iri('c001'))}</code>）を持ち、そのページには JSON-LD が入っています。主催者は <code>owl:sameAs</code> で、賞・行事・所在地は <code>dcterms:isPartOf</code>・<code>schema:about</code>・<code>schema:location</code> で Wikidata につないでいます。</p>

<h2>更新のしかた</h2>
<p>台帳の原本は <code>src/calls.csv</code>（表計算ソフトで直せます）。毎月、各公募の出典を読み直して確認日を新しくし、区分が変わったら <code>src/history.csv</code> に1行足して <code>python3 build.py</code> を実行します。変化は <code>airl:PolicyChange</code> として公開され、「去年は禁止だった賞が、今年は申告制になった」といった流れを問えるようになります。</p>

<script id="data" type="application/json">{json.dumps(js_rows, ensure_ascii=False).replace("</", "<\\/")}</script>
<script>
(function(){{
var L={json.dumps(levels_js, ensure_ascii=False)};
var F={json.dumps(fields_js, ensure_ascii=False)};
var rows=JSON.parse(document.getElementById('data').textContent);
var on={{}};Object.keys(L).forEach(function(k){{on[k]=true;}});
var chips=document.getElementById('chips');
Object.keys(L).forEach(function(k){{
  var n=rows.filter(function(r){{return r.level===k;}}).length; if(!n) return;
  var b=document.createElement('button');b.className='chip';b.type='button';
  b.textContent=k+' '+L[k].label+'（'+n+'）';b.setAttribute('aria-pressed','true');b.style.background=L[k].color;
  b.onclick=function(){{on[k]=!on[k];b.setAttribute('aria-pressed',on[k]?'true':'false');b.style.background=on[k]?L[k].color:'';draw();}};
  chips.appendChild(b);
}});
function esc(s){{return String(s).replace(/[&<>"']/g,function(c){{return {{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c];}});}}
function today(){{var d=new Date();return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2);}}
function draw(){{
  var q=document.getElementById('q').value.trim().toLowerCase();
  var f=document.getElementById('field').value;
  var open=document.getElementById('open').checked;var t=today();
  var out=rows.filter(function(r){{
    if(!on[r.level]) return false;
    if(f && r.fields.indexOf(f)<0) return false;
    if(open && r.deadline && r.deadline<t) return false;
    if(q && (r.name+r.org+r.quote+r.summary).toLowerCase().indexOf(q)<0) return false;
    return true;
  }}).sort(function(a,b){{return (a.deadline||'9999')<(b.deadline||'9999')?-1:1;}});
  document.getElementById('count').textContent=out.length+'件';
  document.getElementById('list').innerHTML=out.map(function(r){{
    var lv=L[r.level];
    return '<article class="card" style="--lv:'+lv.color+'">'+
      '<span class="badge" style="background:'+lv.color+'">'+r.level+' '+esc(lv.label)+'</span>'+
      (r.scope?' <span class="meta">対象：'+esc(r.scope)+'</span>':'')+
      (r.personal?' <span class="meta">・本人の創作の定めあり</span>':'')+
      '<h3><a href="call/'+r.id+'/">'+esc(r.name)+'</a></h3>'+
      '<div class="row"><span>'+esc(r.org)+'</span><span>締切 '+(r.deadline||'未定')+'</span><span>'+r.fields.map(function(x){{return esc(F[x]);}}).join('・')+'</span></div>'+
      '<p>'+esc(r.summary)+'</p>'+
      (r.quote?'<blockquote>「'+esc(r.quote)+'」<cite><a href="'+esc(r.source)+'">出典</a>（'+esc(r.stype)+'、'+r.checked+' 確認）</cite></blockquote>':
        '<p class="meta"><a href="'+esc(r.source)+'">出典</a>（'+esc(r.stype)+'、'+r.checked+' 確認）</p>')+
      '</article>';
  }}).join('')||'<p class="meta">当てはまる公募はありません。</p>';
}}
['q','field','open'].forEach(function(id){{document.getElementById(id).addEventListener('input',draw);}});
draw();
}})();
</script>
"""
    write("index.html", page("AIルール台帳", body, "", dataset_ld,
                             "日本の公募・コンテストの生成AIの定めを、原文・出典・確認日つきで8区分に整理したオープンデータ（LOD）。"))

    # 1件ごとのページ
    hist_by = {}
    for h in history:
        hist_by.setdefault(h["call_id"], []).append(h)
    for r in rows:
        s = call_iri(r["id"])
        lv = LEVEL[r["level"]]
        props = [
            ("IRI", f"<code>{e(s)}</code>"),
            ("主催者", f'<a href="../../org/#{e(r["organizer_slug"])}">{e(r["organizer"])}</a>'
             + "".join(" ・ " + wd_link(q) for q in r["organizer_wikidata"].split())),
            ("締切", e(r["deadline"] or "未定")),
            ("分野", "・".join(e(FIELD[f][1]) for f in r["fields"].split())),
            ("生成AIの区分", f'{badge(r["level"])} <span class="meta">{e(lv[4])}</span>'),
            ("定めの対象", e(SCOPE[r["scope"]][1]) if r["scope"] else "—"),
            ("要約", e(r["summary"])),
            ("本人の創作の定め", ("あり：「" + e(r["personal_quote"]) + "」") if r["personal_clause"] == "yes" else "なし"),
            ("公式のページ", f'<a href="{e(r["url"])}">{e(r["url"])}</a>'),
            ("出典", f'<a href="{e(r["source"])}">{e(r["source"])}</a>（{e(SOURCE_TYPE[r["source_type"]][1])}）'),
            ("確認日", e(r["checked_on"])),
        ]
        for q in r["related_wikidata"].split():
            label = {"isPartOf": "賞のシリーズ", "about": "テーマ", "location": "所在地"}[r["related_relation"]]
            props.append((label, wd_link(q)))
        if r["note"]:
            props.append(("注記", e(r["note"])))
        for h in hist_by.get(r["id"], []):
            props.append(("定めの変化", f'{e(h["changed_on"])}：{badge(h["from_level"])} → {badge(h["to_level"])} {e(h["note"])}'))
        dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in props)
        quote = (f'<blockquote>「{e(r["quote"])}」<cite>{e(r["organizer"])}の要項より（{e(r["checked_on"])} 確認）</cite></blockquote>'
                 if r["quote"] else '<p class="meta">要項の原文は引用していません（定めがない、または原文が日本語でないため）。</p>')
        subjects = [s, org_iri(r["organizer_slug"])] + [s + "#change-" + h["changed_on"] for h in hist_by.get(r["id"], [])]
        body = f"""
<p class="kicker"><a href="../../">AIルール台帳</a> ・ {e(r["id"])}</p>
<h1 style="font-size:clamp(24px,4vw,34px)">{e(r["name"])}</h1>
<p>{badge(r["level"])}</p>
{quote}
<dl class="props">{dl}</dl>
<p class="meta">このページのデータ：<a href="../../data/calls.ttl">Turtle</a>・<a href="../../data/calls.jsonld">JSON-LD</a>（この1件の JSON-LD はページの中にも入っています）</p>
"""
        write(f"call/{r['id']}/index.html",
              page(f"{r['name']}｜AIルール台帳", body, "../../", node_jsonld(data, subjects, prefixes),
                   f"{r['name']} の生成AIの定め：{lv[2]}。{r['summary']}"))

    # 主催者
    orgs = {}
    for r in rows:
        orgs.setdefault(r["organizer_slug"], {"name": r["organizer"], "wd": r["organizer_wikidata"].split(), "calls": []})
        orgs[r["organizer_slug"]]["calls"].append(r)
    items = []
    for slug, o in orgs.items():
        calls = "".join(f'<li>{badge(c["level"])} <a href="../call/{c["id"]}/">{e(c["name"])}</a></li>' for c in o["calls"])
        wd = " ・ ".join(wd_link(q) for q in o["wd"]) or '<span class="meta">Wikidata にはまだ項目がない</span>'
        items.append(f'<section id="{e(slug)}" class="card" style="--lv:var(--line)"><h3>{e(o["name"])}</h3>'
                     f'<div class="row"><code>{e(org_iri(slug))}</code></div><p>{wd}</p><ul>{calls}</ul></section>')
    linked = sum(1 for o in orgs.values() if o["wd"])
    body = f"""
<p class="kicker"><a href="../">AIルール台帳</a> ・ 主催者</p>
<h1 style="font-size:clamp(24px,4vw,34px)">主催者と Wikidata</h1>
<p>{len(orgs)} の主催者のうち {linked} 件を <code>owl:sameAs</code> で Wikidata の項目につないでいます。項目がない主催者は、この台帳の IRI だけを持ちます。</p>
<div class="list">{''.join(items)}</div>
"""
    write("org/index.html", page("主催者｜AIルール台帳", body, "../", None, "AIルール台帳の主催者と Wikidata とのつながり。"))


def build_vocab_html(vocab, prefixes):
    e = html.escape
    secs = []
    for s in vocab.order:
        if not s.startswith(VOCAB):
            continue
        local = s[len(VOCAB):]
        po = vocab.subjects[s]
        types = [compact(o[1], prefixes) for p, o in po if p == NS["rdf"] + "type"]
        labels = [f'{e(o[1])} <span class="meta">@{o[2]}</span>' for p, o in po
                  if p in (NS["rdfs"] + "label", NS["skos"] + "prefLabel") and o[0] == "lit"]
        defs = [e(o[1]) for p, o in po if p in (NS["rdfs"] + "comment", NS["skos"] + "definition") and o[0] == "lit"]
        extra = ""
        if local in LEVEL:
            extra = " " + badge(local)
        secs.append(f'<section id="{e(local)}" class="card" style="--lv:var(--line)"><h3><code>airl:{e(local)}</code>{extra}</h3>'
                    f'<div class="row">{" ・ ".join(e(t) for t in types)}</div><p>{" / ".join(labels)}</p>'
                    + "".join(f"<p>{d}</p>" for d in defs) + "</section>")
    body = f"""
<p class="kicker"><a href="../">AIルール台帳</a> ・ 語彙</p>
<h1 style="font-size:clamp(24px,4vw,34px)">AIルール台帳の語彙</h1>
<p>名前空間 <code>{e(VOCAB)}</code>（接頭辞 <code>airl:</code>）。機械で読む形は <a href="airl.ttl">airl.ttl</a>。schema.org・Dublin Core・DCAT・SKOS をそのまま使い、足りないところだけをここで定めています。</p>
<div class="list">{''.join(secs)}</div>
"""
    write("vocab/index.html", page("語彙｜AIルール台帳", body, "../", None, "AIルール台帳のクラス・プロパティと区分の概念体系。"))


def build_csv(rows):
    path = ROOT / "data/calls.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = ["id", "iri", "name", "organizer", "organizer_iri", "organizer_wikidata", "related_wikidata",
            "fields", "deadline", "ai_policy", "ai_policy_label_ja", "ai_policy_label_en", "ai_scope",
            "personal_creation_clause", "personal_creation_quote", "policy_summary", "policy_quote",
            "official_url", "source", "source_type", "checked_on", "note"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(cols)
        for r in rows:
            lv = LEVEL[r["level"]]
            w.writerow([r["id"], call_iri(r["id"]), r["name"], r["organizer"], org_iri(r["organizer_slug"]),
                        " ".join("http://www.wikidata.org/entity/" + q for q in r["organizer_wikidata"].split()),
                        " ".join("http://www.wikidata.org/entity/" + q for q in r["related_wikidata"].split()),
                        r["fields"], r["deadline"], r["level"], lv[2], lv[3], r["scope"],
                        "true" if r["personal_clause"] == "yes" else "false", r["personal_quote"],
                        r["summary"], r["quote"], r["url"], r["source"], r["source_type"], r["checked_on"], r["note"]])


SPARQL = """# AIルール台帳 — SPARQL の例
# data/calls.ttl と vocab/airl.ttl を読みこんだ SPARQL の処理系（Apache Jena の arq、rdflib など）で動きます。
# 例4 は Wikidata の SPARQL エンドポイントに問い合わせる SERVICE を使います。

PREFIX airl:    <{VOCAB}>
PREFIX schema:  <https://schema.org/>
PREFIX skos:    <http://www.w3.org/2004/02/skos/core#>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX owl:     <http://www.w3.org/2002/07/owl#>
PREFIX rdfs:    <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:     <http://www.w3.org/2001/XMLSchema#>
PREFIX wdt:     <http://www.wikidata.org/prop/direct/>

# ---- 例1：区分ごとの件数
SELECT ?notation ?label (COUNT(?call) AS ?n) WHERE {{
  ?call a airl:OpenCall ; airl:aiPolicy ?lv .
  ?lv skos:notation ?notation ; skos:prefLabel ?label .
  FILTER(lang(?label) = "ja")
}} GROUP BY ?notation ?label ORDER BY ?notation

# ---- 例2：文章の生成AIを（申告つきでも）使ってよい公募を、締切の早い順に
SELECT ?name ?deadline ?notation ?quote WHERE {{
  ?call a airl:OpenCall ; schema:name ?name ; airl:aiPolicy ?lv ; airl:aiScope ?scope .
  ?lv skos:notation ?notation .
  FILTER(?notation IN ("L4", "L5", "L6"))
  FILTER(?scope IN (airl:scope-text, airl:scope-all))
  OPTIONAL {{ ?call airl:entryDeadline ?deadline }}
  OPTIONAL {{ ?call airl:policyQuote ?quote }}
}} ORDER BY ?deadline

# ---- 例3：AIの定めはないが「本人の創作」を求める公募（解釈が分かれやすいもの）
SELECT ?name ?pq ?source WHERE {{
  ?call a airl:OpenCall ; schema:name ?name ; airl:aiPolicy airl:LN ;
        airl:personalCreationClause true ; airl:personalCreationQuote ?pq ; dcterms:source ?source .
}}

# ---- 例4：主催者が Wikidata で何であるか（自治体・企業・団体）と区分を並べる
SELECT ?orgName ?typeLabel ?notation WHERE {{
  ?call a airl:OpenCall ; schema:organizer ?org ; airl:aiPolicy/skos:notation ?notation .
  ?org schema:name ?orgName ; owl:sameAs ?wd .
  SERVICE <https://query.wikidata.org/sparql> {{
    ?wd wdt:P31 ?type .
    ?type rdfs:label ?typeLabel . FILTER(lang(?typeLabel) = "ja")
  }}
}}

# ---- 例5：定めの変化（毎月の確かめ直しで区分が変わったもの）
SELECT ?name ?changedOn ?from ?to WHERE {{
  ?c a airl:PolicyChange ; airl:call ?call ; airl:changedOn ?changedOn ;
     airl:fromPolicy/skos:notation ?from ; airl:toPolicy/skos:notation ?to .
  ?call schema:name ?name .
}} ORDER BY DESC(?changedOn)

# ---- 例6：確認から90日を過ぎた記録（確かめ直しの順番を決める）
SELECT ?name ?checked WHERE {{
  ?call a airl:OpenCall ; schema:name ?name ; airl:checkedOn ?checked .
  FILTER(?checked < "{STALE}"^^xsd:date)
}} ORDER BY ?checked
"""


def main():
    rows = read_csv(ROOT / "src/calls.csv")
    history = read_csv(ROOT / "src/history.csv")
    check(rows, history)
    prefixes = ["rdf", "rdfs", "owl", "xsd", "skos", "dcterms", "dcat", "void", "schema", "freq", "wd", "airl"]
    vocab = build_vocab()
    data = build_data(rows, history)
    head = [f"AIルール台帳 v{VERSION}（{MODIFIED}）", f"{BASE}", "License: CC BY 4.0 " + LICENSE,
            "このファイルは build.py が src/calls.csv から作ります。直すときは src/ を直してください。"]
    write("data/calls.ttl", to_turtle(data, prefixes, head))
    write("data/calls.jsonld", json.dumps(to_jsonld(data, prefixes), ensure_ascii=False, indent=1) + "\n")
    write("vocab/airl.ttl", to_turtle(vocab, prefixes, [f"AIルール台帳の語彙 v{VERSION}", ONTOLOGY, "License: CC BY 4.0"]))
    build_csv(rows)
    stale = (dt.date.fromisoformat(MODIFIED) - dt.timedelta(days=90)).isoformat()
    write("sparql/examples.rq", SPARQL.format(VOCAB=VOCAB, STALE=stale))
    build_html(rows, history, data, prefixes)
    build_vocab_html(vocab, prefixes)
    write(".nojekyll", "")
    print(f"{len(rows)} calls, {data.count()} data triples, {vocab.count()} vocab triples -> {ROOT}")


if __name__ == "__main__":
    main()
