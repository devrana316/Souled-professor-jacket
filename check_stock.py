"""Alert on Telegram when a size is in stock on The Souled Store."""
import json
import os
import re
import sys

import requests

SLUG = "x-men-professor-men-jackets"
PRODUCT_URL = "/".join(["https:/", "www.thesouledstore.com", "product", SLUG])
SIZE = "XL"

# Field names (lowercase, no underscores) that may hold stock for a size
STOCK_KEYS = {"qty", "quantity", "stock", "stockqty", "availableqty",
              "availablequantity", "inventory", "inventoryquantity",
              "instock", "isinstock"}
SIZE_KEYS = {"size", "sizename", "name", "label", "value", "title", "option"}


def norm(key):
    return str(key).lower().replace("_", "")


def find_size_records(data):
    """Return (stock_value, record) for every object describing SIZE."""
    found = []
    if isinstance(data, dict):
        is_size = any(
            norm(k) in SIZE_KEYS and str(v).strip().upper() == SIZE
            for k, v in data.items())
        if is_size:
            for k, v in data.items():
                if norm(k) in STOCK_KEYS:
                    try:
                        found.append((float(v), data))
                        break
                    except (TypeError, ValueError):
                        pass
        for v in data.values():
            found += find_size_records(v)
    elif isinstance(data, list):
        for v in data:
            found += find_size_records(v)
    return found


def load_page_data():
    """Open the page in a real browser and collect the JSON it loads."""
    from playwright.sync_api import sync_playwright

    payloads = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(locale="en-IN")
        responses = []
        page.on("response", lambda r: responses.append(r))
        main = page.goto(PRODUCT_URL, wait_until="domcontentloaded",
                         timeout=60000)
        page.wait_for_timeout(10000)
        print("Page status:", main.status, "| title:", page.title())

        for r in responses:
            if "json" in r.headers.get("content-type", ""):
                try:
                    payloads.append((r.url, r.json()))
                except Exception:
                    pass

        for text in page.eval_on_selector_all(
                "script[type='application/json']",
                "els => els.map(e => e.textContent)"):
            try:
                payloads.append(("embedded page data", json.loads(text)))
            except ValueError:
                pass
        browser.close()
    return payloads


def check():
    payloads = load_page_data()
    records = []
    for url, data in payloads:
        # Only trust data about THIS product, not "you may also like" items
        if SLUG in url or SLUG in json.dumps(data):
            records += find_size_records(data)

    if records:
        states = {qty > 0 for qty, _ in records}
        if len(states) == 1:
            return states.pop()

    print("\n--- DEBUG: send this log back ---")
    for url, data in payloads:
        text = json.dumps(data)
        print("JSON:", url.split("?")[0], len(text), "chars")
        for m in list(re.finditer(r'"XL"', text))[:3]:
            print("    ...", text[max(0, m.start() - 200):m.end() + 200])
    raise RuntimeError("Could not determine XL stock")


def send_telegram(message):
    token = os.environ["TELEGRAM_TOKEN"].strip()
    chat_id = os.environ["TELEGRAM_CHAT_ID"].strip()
    url = "/".join(["https:/", "api.telegram.org", "bot" + token,
                    "sendMessage"])
    r = requests.post(url, json={"chat_id": chat_id, "text": message},
                      timeout=30)
    if not r.ok:
        sys.exit(f"Telegram error {r.status_code}: {r.text}")


if __name__ == "__main__":
    if os.environ.get("TEST_ALERT") == "true":
        send_telegram("Test: your stock monitor can reach you.")
        print("Test message sent")
    if check():
        send_telegram(f"IN STOCK: size {SIZE}\n{PRODUCT_URL}")
        print("In stock, alert sent")
    else:
        print(f"Size {SIZE} is out of stock")
