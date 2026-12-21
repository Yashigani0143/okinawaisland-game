import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
import hashlib
import os

JSON_PATH = "okinawa_real_link.json"

# 日本語キーワードを安全なURL形式に変換して設定
query = urllib.parse.quote("沖縄 観光 OR 経済")
RSS_URLS = [
    "https://google.com" + query + "&hl=ja&gl=JP&ceid=JP:ja"
]
    f"https://google.com{query}&hl=ja&gl=JP&ceid=JP:ja"
]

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
            link = item.findtext("link") or ""
            pub_date = item.findtext("pubDate") or ""
            source_el = item.find("source")
            source_name = source_el.text if source_el is not None else "RSS配信"

            item_id = "auto-" + hashlib.md5(link.encode("utf-8")).hexdigest()[:8]
            items.append({
                "id": item_id,
                "title": title.split(" - ")[0],
                "status": "draft",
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
    print(f"完了: {added}件の新規ニュースを draft として追加しました。")

if __name__ == "__main__":
    main()
