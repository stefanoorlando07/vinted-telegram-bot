import os
import threading
import time
import requests
from flask import Flask, jsonify

# ========== ENVIRONMENT VARIABLES ==========
BOT_TOKEN = os.environ.get("BOT_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")
GOOGLE_CREDS = os.environ.get("GOOGLE_CREDS")  # JSON di Google Sheets (opzionale)

if not BOT_TOKEN or not CHAT_ID:
    raise Exception("Devi impostare BOT_TOKEN e CHAT_ID su Railway!")

# ========== GOOGLE SHEETS (OPZIONALE) ==========
sheet = None
if GOOGLE_CREDS:
    try:
        import gspread
        from oauth2client.service_account import ServiceAccountCredentials
        import json

        creds_dict = json.loads(GOOGLE_CREDS)
        scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
        client = gspread.authorize(creds)
        sheet = client.open("VintedBot").sheet1
    except Exception as e:
        print("Errore Google Sheets:", e)


# ========== LISTA DELLE RICERCHE ==========
SEARCHES = [
    {"brand": "Nike", "category": "tuta", "price": 35},
    {"brand": "Nike", "category": "scarpe", "price": 30},
    {"brand": "Nike", "category": "felpa", "price": 30},
    {"brand": "Nike", "category": "maglione", "price": 30},
    {"brand": "Nike", "category": "giacca", "price": 40},

    {"brand": "Ralph Lauren", "category": "tuta", "price": 50},
    {"brand": "Ralph Lauren", "category": "polo", "price": 30},
    {"brand": "Ralph Lauren", "category": "giacca", "price": 60},
    {"brand": "Ralph Lauren", "category": "felpa", "price": 40},
    {"brand": "Ralph Lauren", "category": "maglione", "price": 40},

    {"brand": "Lacoste", "category": "tuta", "price": 50},
    {"brand": "Lacoste", "category": "felpa", "price": 40},
    {"brand": "Lacoste", "category": "maglione", "price": 40},

    {"brand": "Adidas", "category": "tuta", "price": 35},
    {"brand": "Adidas", "category": "felpa", "price": 25},
    {"brand": "Adidas", "category": "maglione", "price": 25},

    {"brand": "Blauer", "category": "giacca", "price": 50},
    {"brand": "Canada Goose", "category": "giacca", "price": 50},

    {"brand": "North Face", "category": "giacca", "price": 35},
    {"brand": "North Face", "category": "felpa", "price": 20},
    {"brand": "North Face", "category": "maglione", "price": 20},
    {"brand": "North Face", "category": "tuta", "price": 30},

    {"brand": "Tommy Hilfiger", "category": "tuta", "price": 40},
    {"brand": "Tommy Hilfiger", "category": "felpa", "price": 30},
    {"brand": "Tommy Hilfiger", "category": "maglione", "price": 30},
]


# ========== COSTRUISCI URL ==========
def build_url(brand, category, price):
    search = f"{brand} {category}".replace(" ", "+")
    return f"https://www.vinted.it/api/v2/catalog/items?search_text={search}&price_to={price}"


API_URLS = [build_url(s["brand"], s["category"], s["price"]) for s in SEARCHES]


# ========== INVIO TELEGRAM ==========
def send_telegram(text, photo_url=None):
    try:
        if photo_url:
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
            requests.get(url, params={
                "chat_id": CHAT_ID,
                "photo": photo_url,
                "caption": text
            })
        else:
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
            requests.get(url, params={
                "chat_id": CHAT_ID,
                "text": text
            })
    except Exception as e:
        print("Errore Telegram:", e)


# ========== SEEN ITEMS ==========
seen_items = set()


# ========== BOT LOOP ==========
def bot_loop():
    global seen_items
    print("BOT AVVIATO — controllo ogni 15 secondi…")

    while True:
        for s, url in zip(SEARCHES, API_URLS):
            try:
                data = requests.get(url).json()
                items = data.get("items", [])

                for it in items:
                    item_id = str(it["id"])
                    if item_id in seen_items:
                        continue

                    seen_items.add(item_id)

                    title = it.get("title", "N/A")
                    price = it.get("price", "N/A")
                    condition = it.get("condition_title", "N/A")
                    size = it.get("size_title", "N/A")
                    link = f"https://www.vinted.it/items/{item_id}"

                    msg = (
                        f"🔥 NUOVO ARTICOLO TROVATO!\n"
                        f"{s['brand']} — {s['category']}\n"
                        f"💶 Prezzo: {price}€\n"
                        f"📌 {title}\n"
                        f"🎽 Taglia: {size}\n"
                        f"🛠 Condizione: {condition}\n"
                        f"🔗 {link}"
                    )

                    photo_url = None
                    try:
                        photo_url = it["photo"]["url"]
                    except:
                        pass

                    send_telegram(msg, photo_url)

                    if sheet:
                        try:
                            sheet.append_row([
                                item_id, s["brand"], s["category"], price,
                                title, size, condition, link, "Trovato"
                            ])
                        except:
                            pass

            except Exception as e:
                print("Errore:", e)

        time.sleep(15)


# ========== THREAD ==========
threading.Thread(target=bot_loop, daemon=True).start()


# ========== FLASK DASHBOARD ==========
app = Flask(__name__)

@app.route("/")
def dashboard():
    return jsonify({
        "items_found": len(seen_items),
        "items": list(seen_items)
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))