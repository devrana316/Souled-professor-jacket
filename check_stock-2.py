"""Alert on Telegram when a size is in stock on The Souled Store."""
import json
import os
import sys

import requests

SLUG = "x-men-professor-men-jackets"
PRODUCT_URL = "/".join(["https:/", "www.thesouledstore.com", "product", SLUG])
SIZE = "XL"

def find_size_stock(data):
    """Return the stock of every variant whose size attribute is SIZE."""
    found = []
    if isinstance(data, dict):
        attrs = data.get("attributes")
        if "stock" in data and isinstance(attrs, list) and any(
                a.get("name") == "size" and a.get("value") == SIZE
                for a in attrs):
            found.append(int(data["stock"]))
        for v in data.values():
            found += find_size_stock(v)
    elif isinstance(data, list):
        for v in data:
            found += find_size_stock(v)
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
    wanted = f"/product/{SLUG}/inventory"
    for url, data in payloads:
        if url.split("?")[0].endswith(wanted):
            stock = find_size_stock(data)
            if stock:
                print(f"Size {SIZE} stock count: {sum(stock)}")
                return sum(stock) > 0

    print("URLs seen:", *[u.split("?")[0] for u, _ in payloads], sep="\n")
    raise RuntimeError("Could not read XL stock from the inventory data")


def send_telegram(message, silent=False):
    token = os.environ["TELEGRAM_TOKEN"].strip()
    chat_id = os.environ["TELEGRAM_CHAT_ID"].strip()
    url = "/".join(["https:/", "api.telegram.org", "bot" + token,
                    "sendMessage"])
    r = requests.post(url, json={"chat_id": chat_id, "text": message,
                            "disable_notification": silent},
                      timeout=30)
    if not r.ok:
        sys.exit(f"Telegram error {r.status_code}: {r.text}")


if __name__ == "__main__":
    if os.environ.get("TEST_ALERT") == "true":
        send_telegram("Test: your stock monitor can reach you.")
        print("Test message sent")
    try:
        in_stock = check()
    except Exception:
        send_telegram(f"Could not check size {SIZE}. See the GitHub Actions log.")
        raise
    if in_stock:
        send_telegram(f"IN STOCK: size {SIZE}\n{PRODUCT_URL}")
    else:
        send_telegram(f"Out of stock: size {SIZE}", silent=True)
    print("In stock" if in_stock else "Out of stock", "- message sent")
