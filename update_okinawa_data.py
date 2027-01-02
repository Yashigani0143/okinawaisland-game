import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
import hashlib
import os
import re

JSON_PATH = "okinawa_real_link.json"
DICT_PATH = "forecast_dict.json"

# 1. 多種サイト横断RSS（観光・経済IT農業・気象台風の3ルート）
host = "https://news." + "google.com" + "/rss/search?q="
tail = "&hl=ja&gl=JP&ceid=JP:ja"

RSS_SOURCES = [
    ("観光・リゾート", host + urllib.parse.quote("沖縄 観光 OR インバウンド OR ホテル") + tail),
    ("経済・産業", host + urllib.parse.quote("沖縄 経済 OR IT OR 農業 OR 特産") + tail),
    ("気象・防災", host + urllib.parse.quote("沖縄 台風 OR 大雨 OR 気象") + tail),
]

# 2. 【構築型】重要ルール（ブレない固定基準）
CORE_PLUS_2 = ["過去最高", "過去最多", "大型開業", "新規就航", "大幅増"]
CORE_PLUS_1 = ["増加", "開業", "オープン", "好調", "誘致", "拡大", "増便", "回復", "支援", "人気"]
CORE_MINUS_2 = ["台風接近", "暴風", "直撃", "緊急事態", "大幅減", "開催中止"]
CORE_MINUS_1 = ["減少", "台風", "物価高", "人手不足", "値上げ", "中止", "低迷", "赤字", "懸念", "警戒"]

STOP_WORDS = {"沖縄", "県内", "那覇", "日本", "今年", "昨年", "発表", "開催", "開始", "調査", "ニュース", "経済", "観光"}

# 3. 【更新型】承認済みニュースから新しいトレンド語を自動学習して辞書更新
def update_learned_dict(data):
    learned = {"plus": [], "minus": [], "updated_at": datetime.now().strftime("%Y-%m-%d")}
    if os.path.exists(DICT_PATH):
        try:
            with open(DICT_PATH, "r", encoding="utf-8") as f:
                old = json.load(f)
                learned["plus"] = old.get("plus", [])
                learned["minus"] = old.get("minus", [])
        except Exception:
            pass

    fixed_all = set(CORE_PLUS_2 + CORE_PLUS_1 + CORE_MINUS_2 + CORE_MINUS_1) | STOP_WORDS

    for item in data.get("news", []):
        if item.get("status") != "approved":
            continue
        idx = int(item.get("forecast_index") or 0)
        if idx == 0:
            continue
        words = re.findall(r"[ァ-ヶー]{3,}|[一-龥]{2,4}", item.get("title", ""))
        for w in words:
            if w in fixed_all:
                continue
            if idx > 0 and w not in learned["plus"] and w not in learned["minus"]:
                learned["plus"].append(w)
            elif idx < 0 and w not in learned["minus"] and w not in learned["plus"]:
                learned["minus"].append(w)

    learned["plus"] = learned["plus"][-50:]
    learned["minus"] = learned["minus"][-50:]

    with open(DICT_PATH, "w", encoding="utf-8") as f:
        json.dump(learned, f, ensure_ascii=False, indent=2)
    return learned

# 構築型＋更新型の両方で景気スコアを算出
def estimate_forecast(title, default_sector, learned):
    score = 0
    for w in CORE_PLUS_2:
        if w in title:
            score += 2
    for w in CORE_PLUS_1:
        if w in title:
            score += 1
    for w in CORE_MINUS_2:
        if w in title:
            score -= 2
    for w in CORE_MINUS_1:
        if w in title:
            score -= 1

    for w in learned.get("plus", []):
        if w in title:
            score += 1
    for w in learned.get("minus", []):
        if w in title:
            score -= 1

    score = max(-3, min(3, score))

    if any(k in title for k in ["台風", "大雨", "警報", "気象"]):
        sector = "気象・台風警戒"
    elif any(k in title for k in ["観光", "ホテル", "航空", "便", "インバウンド", "リゾート"]):
        sector = "観光・リゾート"
    elif any(k in title for k in ["農業", "漁業", "マンゴー", "黒糖", "泡盛", "食品"]):
        sector = "農水・特産"
    elif any(k in title for k in ["IT", "DX", "企業", "投資", "雇用", "開発"]):
        sector = "IT・都市開発"
    else:
        sector = default_sector

    return score, sector

def load_json():
    if os.path.exists(JSON_PATH):
        with open(JSON_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"schema_version": 1, "updated_at": "", "source": "沖縄ビジネスアイランド運営", "news": [], "tourism": [], "hidden_events": [], "rewards": []}

def fetch_rss_items(sector_label, url, learned, limit=3):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    items = []
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            xml_data = res.read()
        root = ET.fromstring(xml_data)
        for item in root.findall(".//item")[:limit]:
            title = item.findtext("title") or ""
            clean_title = title.split(" - ")[0]
            link = item.findtext("link") or ""
            pub_date = item.findtext("pubDate") or ""
            source_el = item.find("source")
            source_name = source_el.text if source_el is not None else "RSS配信"

            score, sector = estimate_forecast(clean_title, sector_label, learned)
            item_id = "auto-" + hashlib.md5(link.encode("utf-8")).hexdigest()[:8]
            items.append({
                "id": item_id,
                "title": clean_title,
                "status": "draft",
                "forecast_index": score,
                "forecast_sector": sector,
                "summary": f"{pub_date[:16]} 配信の沖縄関連トピックです。",
                "date": datetime.now().strftime("%Y-%m-%d"),
                "region_label": "沖縄県内",
                "source_name": source_name,
                "source_url": link
            })
    except Exception as e:
        print(f"取得エラー({sector_label}):", e)
    return items

def main():
    data = load_json()
    learned = update_learned_dict(data)
    existing_ids = {n["id"] for n in data.get("news", [])}

    added = 0
    for sector_label, url in RSS_SOURCES:
        for new_item in fetch_rss_items(sector_label, url, learned):
            if new_item["id"] not in existing_ids:
                data["news"].insert(0, new_item)
                existing_ids.add(new_item["id"])
                added += 1

    data["updated_at"] = datetime.now().strftime("%Y-%m-%d")
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"完了: {added}件追加 / 学習辞書(好況:{len(learned['plus'])}語, 警戒:{len(learned['minus'])}語)")

if __name__ == "__main__":
    main()
