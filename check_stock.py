import os
import requests

PRODUCT_SLUG = "x-men-professor-men-jackets"
API_URL = f"https://thesouledstore.com{PRODUCT_SLUG}"
PRODUCT_URL = f"https://thesouledstore.com{PRODUCT_SLUG}"

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

headers = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Accept": "application/json",
    "Referer": PRODUCT_URL
}

try:
    res = requests.get(API_URL, headers=headers, timeout=15)
    print("HTTP Status:", res.status_code)
    data = res.json()

    # Check both common Souled Store JSON structures for sizes/variations
    product_data = data.get("data", data)
    variations = product_data.get("variations") or product_data.get("sizes") or []
    
    xl_in_stock = False
    found_sizes = []

    for v in variations:
        size = str(v.get("size") or v.get("size_name") or v.get("attribute_value") or "").strip().upper()
        qty = int(v.get("qty") or v.get("stock") or v.get("quantity") or 0)
        found_sizes.append(f"{size}:{qty}")
        if size == "XL" and qty > 0:
            xl_in_stock = True

    print("Sizes detected:", found_sizes if found_sizes else "None (check JSON keys)")

    if xl_in_stock:
        msg = f"🚨 X-Men: Professor Jacket is IN STOCK in Size XL!\n\nBuy now: {PRODUCT_URL}"
        tg_res = requests.post(
            f"https://telegram.org{TOKEN}/sendMessage",
            json={"chat_id": CHAT_ID, "text": msg},
            timeout=10
        )
        print("Telegram alert sent! Status:", tg_res.status_code)
    else:
        print("Size XL is still out of stock.")

except Exception as e:
    print("Error checking stock:", e)
  
