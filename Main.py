import requests
import bs4
import csv
import re
from urllib.parse import unquote
from concurrent.futures import ThreadPoolExecutor, as_completed

cookies = {
    'session-id': '141-4415936-0866437',
    'session-id-time': '2082787201l',
    'i18n-prefs': 'USD',
    'lc-main': 'en_US',
    'skin': 'noskin',
    'ubid-main': '134-9581079-2724363',
    'session-token': 'C23PXxk7tveyGnSfRqbs0NPNEgD2mB+Rvh6Et3AdQdFqog62mNCXFZCc35zAK4M2SuBab8xdxVA6ecbUxiSh7ndbGl4JPDzYyns/HsgpSnhkD2mIERgHXsxwrHedSRhkuI9fUjL0bifytsR8DIcLdEhdY5XjlkxAVyVvmZydFNQq6Cb6InFDHSBIM82EDLlEwEZFZLRz6GCkCsNsOjvvlxWHAXr8QYqQoi4BUQIFDy4JKtDFx4ARtwgmKnqRuYuE8CZLZz+bjMb4MMgH9xC9Yfgl5P7MgviaLg+PUZU0Kvfy2x12Cl7xM383fOoQicHvk+a6x02/2lImMyECYYN3En4WvjjrqBEg',
    'csm-hit': 'tb:s-2SMTWSYK6FSG3EA3W1MF|1757524723518&t:1757524725232&adb:adblk_no',
    'rxc': 'AODHHNZxFmn9AesRtyc',
}

headers = {
    'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
    'accept-language': 'en-GB,en-US;q=0.9,en;q=0.8',
    'priority': 'u=0, i',
    'referer': 'https://www.amazon.com/s?k=music+biography&i=stripbooks&crid=2Z7TT48N1U935&sprefix=music+biography%2Cstripbooks%2C553&ref=nb_sb_noss_1',
    'sec-ch-ua': '"Chromium";v="140", "Not=A?Brand";v="24", "Google Chrome";v="140"',
    'sec-ch-ua-mobile': '?0',
    'sec-ch-ua-platform': '"Windows"',
    'sec-ch-ua-platform-version': '"19.0.0"',
    'sec-fetch-dest': 'document',
    'sec-fetch-mode': 'navigate',
    'sec-fetch-site': 'same-origin',
    'sec-fetch-user': '?1',
    'upgrade-insecure-requests': '1',
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36',
}

params = {
    'k': 'musician biography',
    'i': 'stripbooks',
    'sprefix': 'musicians biography,stripbooks,539',
    'ref': 'nb_sb_noss_2',
    'page': 1
}

def clean_text(text: str) -> str:
    if not text:
        return ""
    return re.sub(r'[\u200e\u200f\u202a-\u202e]', '', text).strip()

def scrape_product(prod_url):
    """Scrapes a single product page and returns its data dict."""
    try:
        req2 = requests.get(prod_url, headers=headers, cookies=cookies, timeout=15)
        soup2 = bs4.BeautifulSoup(req2.content, "lxml")

        title = soup2.find("span", {"id": "productTitle"})
        title = title.text.strip() if title else ""

        author = ""
        author_span = soup2.find("span", {"class": "author notFaded"})
        if author_span and author_span.find("a"):
            author = author_span.find("a").text.strip()

        publisher, pub_date, ISBN_10, ISBN_13, ASIN = "", "", "", "", ""

        detail_div = soup2.find("div", {"id": "detailBullets_feature_div"})
        if detail_div:
            for x in detail_div.find_all("li"):
                text = x.get_text(strip=True)
                if "publisher" in text.lower():
                    publisher = clean_text(text.split(":")[-1])
                elif "publication date" in text.lower():
                    pub_date = clean_text(text.split(":")[-1])
                elif "isbn-10" in text.lower():
                    ISBN_10 = clean_text(text.split(":")[-1])
                elif "isbn-13" in text.lower():
                    ISBN_13 = clean_text(text.split(":")[-1])

        kv_table = soup2.find("table", {"class": "a-keyvalue"})
        if kv_table:
            for row in kv_table.find_all("tr"):
                th = row.find("th")
                td = row.find("td")
                if th and td:
                    key = th.get_text(strip=True).lower()
                    val = td.get_text(strip=True)
                    if "publisher" in key:
                        publisher = clean_text(val)
                    elif "release date" in key or "publication date" in key:
                        pub_date = clean_text(val)
                    elif "isbn-10" in key:
                        ISBN_10 = clean_text(val)
                    elif "isbn-13" in key:
                        ISBN_13 = clean_text(val)
                    elif "asin" in key:
                        ASIN = clean_text(val)

        return {
            "Title": title,
            "Author": author,
            "Publisher": publisher,
            "Publication Date": pub_date,
            "ISBN-10": ISBN_10,
            "ISBN-13": ISBN_13,
            "ASIN": ASIN,
            "Product URL": prod_url,
        }
    except Exception as e:
        print(f"Error scraping {prod_url}: {e}")
        return None

# CSV headings
fieldnames = ["Title", "Author", "Publisher", "Publication Date", "ISBN-10", "ISBN-13", "ASIN", "Product URL"]

with open("amazon_books_thread.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()

    page = 21
    max_pages = 150 # adjust as needed

    while page <= max_pages:
        print(f"Scraping page {page}...")
        params["page"] = page
        response = requests.get("https://www.amazon.com/s", params=params, headers=headers, cookies=cookies)
        soup = bs4.BeautifulSoup(response.content, "lxml")

        products = soup.find_all("div", {"class": "puis-card-container"})
        if not products:
            print("No more products found. Stopping.")
            break

        # Collect all product URLs first
        product_urls = []
        for product in products:
            link_tag = product.find("div", {"data-cy": "title-recipe"})
            if link_tag and link_tag.find("a"):
                prod_url = "https://www.amazon.com" + link_tag.find("a")["href"]
                if "click" not in prod_url and "javascript" not in prod_url:
                    product_urls.append(prod_url)

        rows_to_write = []

        # Use ThreadPoolExecutor to scrape multiple product pages at once
        with ThreadPoolExecutor(max_workers=10) as executor:  # tune workers
            futures = [executor.submit(scrape_product, url) for url in product_urls]
            for future in as_completed(futures):
                data = future.result()
                if data:
                    rows_to_write.append(data)

        writer.writerows(rows_to_write)
        print(f"Page {page} saved with {len(rows_to_write)} books.")

        page += 1
