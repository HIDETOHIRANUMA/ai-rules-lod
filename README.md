# AIルール台帳（ai-rules-lod）

**「その公募、AIを使っていいの？」を機械で読めるようにするオープンデータです。**

日本の公募・コンテスト・賞の要項にある「生成AIの定め」を、**要項の原文・出典 URL・確認日**つきで、8つの区分に整理した Linked Open Data です。主催者と賞は Wikidata につなぎ、毎月確かめ直して、定めが変わったらその変化（`airl:PolicyChange`）も記録します。

- 一覧ページ：https://hidetohiranuma.github.io/ai-rules-lod/
- 版：v0.1.1（2026-12-14）・24件
- 訂正（2026-12-14） [伊藤園 第38回（c001）](https://user.shinhaiku.com/#/terms) の応募規定を再確認し、俳句の創作を対象に LN から L0 に訂正しました。本人入力の要件も別に記録しています。主催者の規定変更を示すものではありません。
- ライセンス：CC BY 4.0（要項からの引用は、各主催者の要項からの短い引用です）

## なぜ作ったか

生成AIの扱いは、公募ごとに書き方がばらばらです。「生成AIの使用は不可」「画像生成AI使用不可」「主要な構成要素としては認めない」「使った場合はタグを付ける」「制限はありません」——どれも1行ですが、意味は大きく違います。応募する人は毎回すべての要項を読み直し、主催する人は他の公募がどう決めているかを比べられません。

この台帳は、その1行を**原文のまま**残し、同じ物差し（8つの区分）で並べます。区分だけでなく原文と出典があるので、区分の付け方に異論があっても、読む人が自分で確かめられます。

## 8つの区分（`airl:AIPolicyScheme`）

| 記号 | 区分 | 意味 |
|---|---|---|
| L0 | 全面禁止 | 生成AIの使用を、作品のどの部分でも認めない |
| L1 | 生成物の使用禁止 | AIが出力した文章・画像などを作品に使うことを認めない（出力を使わない利用の扱いは定めていない） |
| L2 | 補助のみ可 | アイデア出しや構成の相談など、創作の補助としてだけ使ってよい |
| L3 | 主要部分は不可 | 生成物を作品の主要な構成要素にすることを認めない |
| L4 | 申告すれば可 | 使ってよいが、タグや略歴欄などで使い方を申告する |
| L5 | 制限なし | 生成AIの使用に制限がないと明記している |
| L6 | AIが条件 | 生成AIを使った作品だけが対象 |
| LN | 定めなし | 要項に生成AIについての定めがない |

「本人が創作したもの」「本人が記入・入力すること」を求める文は、AIの区分とは別に `airl:personalCreationClause` と `airl:personalCreationQuote` に記録します。定めがない（LN）のに本人の創作を求める公募は、AIの扱いが読む人の解釈にゆだねられているので、例3 の SPARQL で一覧にできます。

## ファイル

| ファイル | 中身 |
|---|---|
| `data/calls.ttl` | 台帳（Turtle）。データセットの説明（DCAT・VoID）を含む |
| `data/calls.jsonld` | 同じ内容の JSON-LD |
| `data/calls.csv` | 同じ内容の CSV（UTF-8、BOM つきなので Excel でそのまま開ける） |
| `vocab/airl.ttl` | 語彙（RDFS・OWL のクラスとプロパティ、SKOS の概念体系4つ） |
| `sparql/examples.rq` | SPARQL の例6つ（区分ごとの件数、使ってよい公募、解釈が分かれる公募、Wikidata との連携、定めの変化、確かめ直しの順番） |
| `index.html` | 絞りこみのできる一覧（外部のライブラリなし） |
| `call/c001/` … | 1件ごとのページ（JSON-LD 入り）。ここが各公募の IRI |
| `org/` | 主催者と Wikidata とのつながり |
| `src/calls.csv` | **台帳の原本**。直すのはここだけ |
| `src/history.csv` | 定めの変化の記録（変わった日、公募、前の区分、後の区分、メモ） |
| `build.py` | 原本から上のファイルをすべて作り直す（Python 3.8 以上、標準ライブラリだけ） |

## IRI の決まり

- 公募：`https://hidetohiranuma.github.io/ai-rules-lod/call/c001`
- 主催者：`https://hidetohiranuma.github.io/ai-rules-lod/org#itoen`（Wikidata に項目があれば `owl:sameAs`）
- 語彙：`https://hidetohiranuma.github.io/ai-rules-lod/vocab#`（接頭辞 `airl:`）
- 賞のシリーズ・テーマ・所在地は `dcterms:isPartOf`・`schema:about`・`schema:location` で Wikidata の項目へ

使っている既存の語彙：schema.org、Dublin Core、DCAT、VoID、SKOS、OWL。

## 1件の例（Turtle）

```turtle
<https://hidetohiranuma.github.io/ai-rules-lod/call/c014>
    a airl:OpenCall, schema:Event ;
    schema:name "第133回 文學界新人賞"@ja ;
    schema:organizer <https://hidetohiranuma.github.io/ai-rules-lod/org#bunshun> ;
    airl:entryDeadline "2027-09-30"^^xsd:date ;
    airl:aiPolicy airl:L4 ;
    airl:aiScope airl:scope-text ;
    airl:policyQuote "執筆にAIを利用した場合には、いかなる用途に用いたかを『略歴』欄に明記すること。"@ja ;
    dcterms:source <https://www.bunshun.co.jp/mag/bungakukai/bungakukai_prize.htm> ;
    airl:sourceType airl:source-official ;
    airl:checkedOn "2026-12-08"^^xsd:date .
```

## 記録の決まり

1. 要項を実際に読んだ公募だけを入れる。読んだ場所が主催者のページなら `official`、要項を写して載せている掲載サイトなら `listing` とし、`dcterms:source` に読んだページを書く。
2. `airl:policyQuote` は要項の文をそのまま写す（言い換えない）。原文を確かめられないとき、原文が日本語でないときは空けて、要約（`airl:policySummary`）だけにする。
3. 区分に迷う書き方は、厳しい方ではなく**書いてある文の範囲**で決め、迷ったことは注記（`rdfs:comment`）に残す。
4. 締切は日本時間。ほかの時間帯のときは注記に書く。

## 更新のしかた（毎月）

1. `src/calls.csv` の各行の出典を読み直し、`checked_on` を新しくする（`sparql/examples.rq` の例6で、確認から90日を過ぎたものから順に）。
2. 区分が変わっていたら、`level` を直し、`src/history.csv` に1行足す。
3. 新しい公募は行を足す（`id` は続き番号）。締切が過ぎた公募も消さずに残す（過去の定めも記録になるため）。
4. `python3 build.py` を実行して、できたファイルをすべてコミットする。

別の場所に置くときは、`AIRL_BASE=https://example.org/airl/ python3 build.py` で IRI の基点を変えて作り直せます。

## 注意

この台帳は、要項を読むための手がかりです。応募の前には、かならず各公募の公式の要項を確かめてください。誤りや、載せてほしい公募は Issue でお知らせください。

---

## English summary

**AI Rules Ledger** records what the rules of Japanese open calls, contests and awards say about generative AI. Each call has an IRI, an AI-policy level from an eight-level SKOS scheme (banned → AI required, plus "not stated"), a verbatim quote of the rule, the source URL, the source type (official page or listing site) and the date it was checked. Organizers and awards are linked to Wikidata. The ledger is re-checked monthly and level changes are published as `airl:PolicyChange` resources. Data: Turtle, JSON-LD, CSV; vocabulary: `vocab/airl.ttl`; licence: CC BY 4.0.
