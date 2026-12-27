import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
import hashlib
import os

JSON_PATH = "okinawa_real_link.json"

query = urllib.parse.quote("沖縄 観光 OR 経済")
host = "news." + "google.com"
path = "/rss/search?q="
RSS_URLS = ["https://" + host + path + query + "&hl=ja&gl=JP&ceid=JP:ja"]

# 半自動：見出しのキーワードから仮の経済予測指数（-2〜+2）と分野を自動判定
def estimate_forecast(title):
    plus_words = ["増加", "過去最高", "最多", "開業", "オープン", "好調", "誘致", "拡大", "増便", "回復", "支援", "公開"]
    minus_words = ["減少", "台風", "物価高", "人手不足", "値上げ", "中止", "低迷", "赤字", "懸念", "警戒"]

    score = 0
    for w in plus_words:
        if w in title:
            score += 1
    for w in minus_words:
        if w in title:
            score -= 1
    score = max(-2, min(2, score))

    if any(k in title for k in ["観光", "ホテル", "航空", "便", "インバウンド", "リゾート", "入域"]):
        sector = "観光・リゾート"
    elif any(k in title for k in ["農業", "漁業", "マンゴー", "黒糖", "泡盛", "食品", "そば"]):
        sector = "農水・特産"
    elif any(k in title for k in ["IT", "DX", "企業", "投資", "雇用", "開発"]):
        sector = "IT・都市開発"
    else:
        sector = "沖縄経済全般"

    return score, sector

def load_json():
    if os.path.exists(JSON_PATH):
        with open(JSON_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "schema_version": 1,
        "updated_at": "",
        "source": "沖縄ビジネスアイランド運営",
        "news": [],
        "tourism": [],
        "hidden_events": [],
        "rewards": []
    }

def fetch_rss_items(url, limit=5):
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

            score, sector = estimate_forecast(clean_title)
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
        print("取得エラー:", e)
    return items

def main():
    data = load_json()
    existing_ids = {n["id"] for n in data.get("news", [])}

    added = 0
    for url in RSS_URLS:
        for new_item in fetch_rss_items(url):
            if new_item["id"] not in existing_ids:
                data["news"].insert(0, new_item)
                existing_ids.add(new_item["id"])
                added += 1

    data["updated_at"] = datetime.now().strftime("%Y-%m-%d")
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"完了: {added}件の新規ニュースを半自動指数つきで追加しました。")

if __name__ == "__main__":
    main()
