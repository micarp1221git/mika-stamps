#!/usr/bin/env python3
"""年末年始（あけおめ・お正月・喪中）の特設ページ akeome/index.html を作り直す。

使い方:
    python3 akeome/build_akeome.py            # 作者ページ（公開）を読んで商品IDを確かめ、index.html を書き出す
    python3 akeome/build_akeome.py --offline  # ネットを見ず、一覧データ（../stamps-data.json）にある物だけで作る

決めごと（2026-12-14）:
  ・並び＝①喪中でも使える ②新着（お正月の特集で販売開始になった物）③年末年始・お正月
  ・③の中は、ひと目で年越し・お正月と分かる物が上、使う人が限られる物が下（12/14 みかさん）
  ・大きな枠は4つまで。各枠で王道の2つを大きく、ほかは小さく並べる（12/14 みかさん「ただ並んでるだけに見える」「ジャムの理論」）
  ・載せるのは、LINE STORE に販売ページがある物だけ（商品IDが取れない物は載せず、最後に名前を出す）
  ・海外の言葉のセット（制作側 config.json の language が ja 以外）は載せない
  ・1セット＝「一言（1行・全角10字まで）」＋メイン画像。説明文・注意書きは足さない
  ・題名と language は制作側（~/line-stickers/sticker/<フォルダ>/config.json）から読む。
    商品IDは ../stamps-data.json → 無ければ LINE STORE の作者ページ（公開）で題名を照らして取る
  ・既存の index.html・build.py・auto_update.py には触らない。push もしない

セットを足す・外す・一言を直すときは、下の SETS の行を書き換えて、もう一度このファイルを実行する。
お正月の特集（828〜831）のセットは、販売開始になって作者ページに出たら、実行し直すだけで「新着」に入る。
"""

from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import sys
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "stamps-data.json"
OUT = HERE / "index.html"
RECORD = HERE / "akeome-data.json"   # 載せた物の控え（題名・商品ID・一言・段）。--offline のときの商品IDの元にもなる
STICKERS = pathlib.Path.home() / "line-stickers" / "sticker"
AUTHOR_URL = "https://store.line.me/stickershop/author/301799/ja"
ALL_URL = "https://micarp1221git.github.io/mika-stamps/"
PAGE_URL = ALL_URL + "akeome/"
# タブのしるし（緑の地＝LINEスタンプの色・黄色い顔＝このページの見出しの色）。LINEのロゴ（緑の地に白いふきだし）には寄せない
ICON = "data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%2064%2064%22%3E%3Crect%20x%3D%224%22%20y%3D%224%22%20width%3D%2256%22%20height%3D%2256%22%20rx%3D%2216%22%20fill%3D%22%2306C755%22%20stroke%3D%22%232A2833%22%20stroke-width%3D%224%22%2F%3E%3Cpath%20d%3D%22M32%2015c-11%200-19.5%206.9-19.5%2015.4%200%205%202.9%209.4%207.5%2012.200L18.6%2050l7.8-4.300c1.8.4%203.6.6%205.6.6%2011%200%2019.5-6.9%2019.5-15.400S43%2015%2032%2015z%22%20fill%3D%22%23FFC93C%22%20stroke%3D%22%232A2833%22%20stroke-width%3D%223.5%22%20stroke-linejoin%3D%22round%22%2F%3E%3Ccircle%20cx%3D%2225.5%22%20cy%3D%2229%22%20r%3D%222.7%22%20fill%3D%22%232A2833%22%2F%3E%3Ccircle%20cx%3D%2238.5%22%20cy%3D%2229%22%20r%3D%222.7%22%20fill%3D%22%232A2833%22%2F%3E%3Cpath%20d%3D%22M25%2035.200c2%202.7%204.4%203.9%207%203.900s5-1.2%207-3.9%22%20fill%3D%22none%22%20stroke%3D%22%232A2833%22%20stroke-width%3D%223%22%20stroke-linecap%3D%22round%22%2F%3E%3C%2Fsvg%3E"
# 共有したときのカードの文（ページの中には出ない）。枠の名前を並べただけにする
DESC = "ボイストレーナーみかの、年末年始のLINEスタンプ。喪中でも使える物、あけおめ、年越し・お正月、年末の連絡。"
LABEL_MAX = 10   # 小さい枠（3列・幅390px・10.5px）で1行に入る字数

SECTIONS = [("mochu", "喪中でも使える"), ("new", "新着のあけおめ"), ("shogatsu", "年越し・お正月"), ("nenmatsu", "年末の連絡")]
# 各段で大きく見せる物（王道）。段ごとに先頭の2つまで。ここに無い段は、並びの先頭2つを大きくする
BIG = {"0405", "0436", "0502", "0581", "0622", "0708", "0529"}
BIG_MAX = 2

# (制作フォルダの番号, 段, 一言)。一言は config の説明文にある場面・相手・言葉だけで書く
SETS = [
    # ── 喪中でも使える ──
    ("0405", "mochu", "喪中の年末年始に"),
    # ── 新着（お正月の特集。販売開始になって作者ページに出た物だけ載る）──
    ("0436", "new", "ひつじ年のあけおめ"),
    ("0415", "new", "動くひつじのあけおめ"),
    ("0447", "new", "広島弁のあけおめ"),
    ("0425", "new", "動く広島弁のあけおめ"),
    ("0496", "new", "関西弁のあけおめ"),
    ("0449", "new", "動く関西弁のあけおめ"),
    ("0465", "new", "博多弁のあけおめ"),
    ("0492", "new", "動く博多弁のあけおめ"),
    ("0472", "new", "名古屋弁のあけおめ"),
    ("0477", "new", "北海道弁のあけおめ"),
    ("0502", "new", "義実家・上司へお正月"),
    ("0503", "new", "年賀状じまいのあとに"),
    ("0504", "new", "目上の方への年賀"),
    ("0505", "new", "筆文字の年賀はがき"),
    ("0585", "new", "家族の近況つき年賀"),
    ("0587", "new", "版画・家族の近況年賀"),
    ("0595", "new", "友だちへの年賀状"),
    ("0601", "new", "友だちへ版画の年賀"),
    ("0614", "new", "お世話になった方へ"),
    ("0624", "new", "先輩・上司へ版画年賀"),
    ("0650", "new", "上司・先輩へ敬語年賀"),
    ("0635", "new", "義実家・親戚へ年賀"),
    ("0640", "new", "親戚へ版画の年賀"),
    ("0661", "new", "ママ友・ご近所へ年賀"),
    ("0696", "new", "ママ友へ版画の年賀"),
    ("0706", "new", "恩師へ敬語の年賀"),
    ("0716", "new", "祖父母への年賀"),
    ("0726", "new", "孫から祖父母へ年賀"),
    ("0736", "new", "離れて暮らす親へ年賀"),
    ("0672", "new", "お正月の家族連絡"),
    ("0683", "new", "初詣の約束とあけおめ"),
    ("0741", "new", "年末年始のツッコミ"),
    ("0752", "new", "あけおめの遅れ報告"),
    ("0758", "new", "年末年始の急ぎの連絡"),
    ("0769", "new", "年末年始の返事に"),
    ("0779", "new", "マンガ好きへあけおめ"),
    ("0791", "new", "友だちへあけおめ返事"),
    # ── 年越し・お正月 → 年末の連絡（段は SECTIONS の2つ）──
    # 並びの決め（2026-12-14 みかさん）: ひと目で「年越し・お正月」と分かる物を上に。
    #   上＝よいお年を・大晦日・初詣・おせち・初売り・書き初め → 帰省 → 仕事納め・忘年会・大掃除・お歳暮
    #   → 下＝使う人が限られる物（冬休みの預かり・単身赴任・師走の返信・バレー）
    # 載せない（12/14 みかさん・数を減らす。ほかは「スタンプの一覧」で見られる）:
    #   0497 孫から祖父母へ帰省／0532 大掃除の分担（足を洗います）／0685 単身赴任／0680 冬休みの預かり／0648 付箋／0710 バレー
    #   0658 忘年会の出欠・会費／0651 冬の帰省の移動（この2つはメイン画像が絵だけで、何のスタンプか分からない）
    #   0515 忘年会の幹事の連絡（忘年会はもう始まっていて、今から幹事はやらない）
    # 載せない（12/14 みかさん「意味が分からない」・スタンプの宣伝にも入れない）:
    #   0431 カメの年末進行／0617 ふるさと納税・年末調整のカニ／0476 年末タコ
    ("0581", "shogatsu", "よいお年を・大晦日"),
    ("0454", "shogatsu", "年末の返事とお礼"),
    ("0539", "shogatsu", "年末年始の集まりに"),
    ("0622", "shogatsu", "帰省・おせち・初詣"),
    ("0565", "shogatsu", "初詣・おみくじで返事"),
    ("0550", "shogatsu", "初詣の待ち合わせ"),
    ("0711", "shogatsu", "初売り・福袋の連絡"),
    ("0560", "shogatsu", "書き初めで新年の返事"),
    ("0704", "shogatsu", "成人式・同窓会の連絡"),
    ("0529", "nenmatsu", "実家へ帰省の連絡"),
    ("0708", "nenmatsu", "仕事納め・良いお年を"),
    ("0632", "nenmatsu", "仕事納め・年内ラスト"),
    ("0400", "nenmatsu", "忘年会の出欠の返事"),
    ("0669", "nenmatsu", "大掃除・ゴミ出し分担"),
    ("0676", "nenmatsu", "お歳暮のお礼と返事"),
]

STYLE = """*{margin:0;padding:0;box-sizing:border-box}
:root{--cream:#FFF6E9;--ink:#33323E;--coral:#FF7A59;--mint:#3FC4B0;--sun:#FFC93C;--line:#2A2833;--mute:#6b6577}
body{background:var(--cream);color:var(--ink);
  font-family:"Hiragino Maru Gothic ProN","ヒラギノ丸ゴ ProN","Hiragino Sans",sans-serif;
  line-height:1.6;-webkit-text-size-adjust:100%}
.wrap{max-width:1080px;margin:0 auto;padding:0 14px 72px}
a{color:inherit}
header{position:relative;text-align:center;padding:30px 12px 8px;overflow:hidden}
header .dots{position:absolute;inset:0;pointer-events:none;
  background-image:radial-gradient(var(--sun) 3px,transparent 3px),radial-gradient(var(--mint) 3px,transparent 3px);
  background-size:52px 52px,52px 52px;background-position:0 0,26px 26px;opacity:.22}
header h1{position:relative;font-size:clamp(24px,6vw,40px);font-weight:800;letter-spacing:.02em;line-height:1.3}
header h1 em{font-style:normal;display:inline-block;position:relative;padding:0 .1em}
header h1 em::after{content:"";position:absolute;left:0;right:0;bottom:.06em;height:.34em;background:var(--sun);border-radius:99px;z-index:-1}
section{margin-top:38px}
section.alt{background:#fff;border-radius:22px;padding:18px 14px 20px;margin-top:34px}
h2{display:inline-block;position:relative;z-index:0;font-size:clamp(19px,4.4vw,24px);font-weight:800;padding:0 .1em;line-height:1.35}
h2::after{content:"";position:absolute;left:0;right:0;bottom:.08em;height:.36em;background:var(--sun);border-radius:99px;z-index:-1;opacity:.9}
.big{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:16px}
.big.one{grid-template-columns:minmax(0,1fr);max-width:300px}
.big.one .card h3{min-height:0}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:14px}
.card{position:relative;min-width:0;background:#fff;border:2.5px solid var(--line);border-radius:18px;padding:10px;
  text-decoration:none;color:inherit;display:flex;flex-direction:column;gap:8px;box-shadow:4px 4px 0 var(--line);
  transition:transform .12s ease,box-shadow .12s ease}
.card:hover{transform:translate(-2px,-3px);box-shadow:7px 8px 0 var(--line)}
.card:active{transform:translate(3px,3px);box-shadow:1px 1px 0 var(--line)}
.thumb{position:relative;background:var(--cream);border-radius:12px;padding:10px;display:flex;align-items:center;justify-content:center;overflow:hidden}
section.alt .thumb{background:var(--cream)}
.thumb::before{content:"";position:absolute;inset:0;background-image:radial-gradient(rgba(51,50,62,.09) 2px,transparent 2px);background-size:14px 14px}
.thumb img{position:relative;display:block;width:100%;height:auto;aspect-ratio:1/1;object-fit:contain;border-radius:8px}
.card h3{font-size:14.5px;font-weight:800;line-height:1.4;min-height:2.8em;text-wrap:balance;word-break:keep-all;overflow-wrap:anywhere}
.grid .card{border-width:2px;border-radius:14px;padding:6px;gap:5px;box-shadow:3px 3px 0 var(--line)}
.grid .thumb{padding:5px;border-radius:9px}
.grid .card h3{font-size:10.5px;line-height:1.35;min-height:2.7em;text-wrap:balance;word-break:keep-all;overflow-wrap:anywhere}
@media(min-width:640px){.big{gap:16px;max-width:720px}.grid{grid-template-columns:repeat(5,minmax(0,1fr));gap:16px}.card h3{font-size:16px}.grid .card h3{font-size:13px}.grid .card{padding:10px}}
footer{margin-top:44px;display:grid;gap:12px;max-width:420px}
footer a{display:block;background:#fff;border:2.5px solid var(--line);border-radius:99px;padding:12px 18px;font-size:15px;font-weight:800;
  text-decoration:none;text-align:center;box-shadow:3px 3px 0 var(--line)}"""


def norm(s: str) -> str:
    return re.sub(r"\s+", "", str(s or ""))


def config_of(no: str) -> dict | None:
    hits = sorted(STICKERS.glob(f"{no}_*/config.json"))
    if not hits:
        return None
    return json.loads(hits[0].read_text(encoding="utf-8"))


def title_of(cfg: dict) -> str:
    lc = cfg.get("line_creators") or {}
    return (lc.get("title_used") or {}).get("ja") or (cfg.get("title") or {}).get("ja") or ""


def store_ids() -> dict[str, str]:
    """作者ページ（公開）から norm(題名)→商品ID。最後のページの次は404になるのでそこで止める。"""
    out: dict[str, str] = {}
    for p in range(1, 60):
        req = urllib.request.Request(f"{AUTHOR_URL}?page={p}",
                                     headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"})
        try:
            h = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
        except Exception:
            break
        found = 0
        for m in re.finditer(r'href="/stickershop/product/(\d+)/ja"(.{0,900}?)</a>', h, re.S):
            t = re.search(r'alt="([^"]+)"', m.group(2))
            if t:
                out.setdefault(norm(html.unescape(t.group(1))), m.group(1))
                found += 1
        if not found:
            break
        time.sleep(0.5)
    return out


def collect(offline: bool) -> tuple[dict, list, list]:
    d = json.loads(DATA.read_text(encoding="utf-8"))
    known = {norm(i["title"]): str(i["id"]) for c in d["categories"] for i in c["items"] if i.get("id")}
    if RECORD.exists():
        for i in json.loads(RECORD.read_text(encoding="utf-8")).get("items", []):
            known.setdefault(norm(i["title"]), str(i["id"]))
    live = {} if offline else store_ids()
    if not offline and not live:
        print("⚠️ 作者ページが読めませんでした（一覧データにある物だけで作ります）")
    items, skipped = [], []
    for no, sec, label in SETS:
        cfg = config_of(no)
        if cfg is None:
            skipped.append((no, "?", "制作フォルダが見つからない"))
            continue
        title = title_of(cfg)
        if str(cfg.get("language") or "ja") != "ja":
            skipped.append((no, title, "海外の言葉のセット"))
            continue
        if len(label) > LABEL_MAX:
            print(f"⚠️ 一言が{LABEL_MAX}字を超えています（1行に入りません）: {no} {label}")
        # 新着（特集）は、いま作者ページに出ている物だけ。ほかは一覧データにあれば載せる
        pid = live.get(norm(title)) or (known.get(norm(title)) if (sec != "new" or offline) else None)
        if not pid:
            skipped.append((no, title, "LINE STORE の作者ページにまだ出ていない（販売ページが無い）"))
            continue
        items.append({"no": no, "section": sec, "label": label, "title": title, "id": int(pid)})
    return d, items, skipped


def wb(label: str) -> str:
    """一言の折り返しは、言葉の切れ目（・ の へ で に を）のあとだけにする"""
    return re.sub(r"([・のへでにを])(?=.)", r"\1<wbr>", html.escape(label))


def render(d: dict, items: list) -> str:
    secs = []
    for key, name in SECTIONS:
        its = [i for i in items if i["section"] == key]
        if not its:
            continue
        def cell(i, big):
            url = d["url_pattern"].replace("<id>", str(i["id"]))
            img = f'<img src="{d["img_pattern"].replace("<id>", str(i["id"]))}" alt="{html.escape(i["title"])}" width="240" height="240">'
            return (f'<a class="card" href="{url}" target="_blank" rel="noopener">'
                    f'<div class="thumb">{img}</div><h3>{wb(i["label"])}</h3></a>')
        bigs = [i for i in its if i["no"] in BIG][:BIG_MAX] or its[:BIG_MAX]
        rest = [i for i in its if i not in bigs]
        body = f'<div class="big{" one" if len(bigs) == 1 else ""}">\n' + "\n".join(cell(i, True) for i in bigs) + "\n</div>"
        if rest:
            body += '\n<div class="grid">\n' + "\n".join(cell(i, False) for i in rest) + "\n</div>"
        alt = ' class="alt"' if len(secs) % 2 else ""
        secs.append(f'<section id="{key}"{alt}><h2>{html.escape(name)}</h2>\n{body}</section>')
    og = next((i for i in items if i["no"] == "0436"), None) or next((i for i in items if i["section"] != "mochu"), items[0])
    og_img = d["img_pattern"].replace("<id>", str(og["id"]))
    return (
        '<!doctype html><html lang="ja"><head><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<title>年末年始のLINEスタンプ｜ボイストレーナーみか</title>\n'
        '<link rel="icon" href="' + ICON + '">\n'
        '<meta name="description" content="' + DESC + '">\n'
        '<meta property="og:title" content="年末年始のLINEスタンプ｜ボイストレーナーみか">\n'
        '<meta property="og:description" content="' + DESC + '">\n'
        '<meta property="og:image" content="' + PAGE_URL + 'ogp-mika.png">\n'
        '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">\n'
        '<meta property="og:type" content="website"><meta name="twitter:card" content="summary_large_image">\n'
        '<meta property="og:url" content="' + PAGE_URL + '">\n'
        f"<style>\n{STYLE}\n</style></head><body><div class=\"wrap\">\n"
        '<header><div class="dots"></div>\n<h1>ボイストレーナーみかの<br><em>年末年始のLINEスタンプ</em></h1></header>\n' + "\n".join(secs) + "\n"
        "<footer>\n"
        f'<a href="{ALL_URL}">スタンプの一覧</a>\n'
        f'<a href="{d["author_page"]}" target="_blank" rel="noopener">LINE STORE の作者ページ</a>\n'
        "</footer>\n</div></body></html>\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    d, items, skipped = collect(a.offline)
    OUT.write_text(render(d, items), encoding="utf-8")
    RECORD.write_text(json.dumps({"items": items}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for key, name in SECTIONS:
        its = [i for i in items if i["section"] == key]
        print(f"■ {name} {len(its)}")
        for i in its:
            print(f'   {i["no"]} {i["id"]} {i["title"]} ｜ {i["label"]}')
    print(f"✅ {OUT} を書き出しました（{len(items)}セット）")
    if skipped:
        print(f"― 載せなかった物 {len(skipped)}")
        for no, t, why in skipped:
            print(f"   {no} {t} ｜ {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
