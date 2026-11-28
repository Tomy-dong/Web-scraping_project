"""Crawl the notices about 住房公积金 on fangchan.com (keyword search page).

The category list is paginated by JavaScript, so a browser drives the pagination.
Detail pages are plain HTML, so they are fetched with lightweight sessions in a
thread pool, which is much faster than opening a browser tab per notice.

For a full-site crawl use ../fangchan_all_in_one.py instead.

Output: data/fangchan_housing_fund.csv
"""

import csv
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from DrissionPage import Chromium, ChromiumOptions, SessionPage
from loguru import logger

CATEGORY = '住房公积金'
LIST_URL = 'http://www.fangchan.com/policylist/index.html?q=%E4%BD%8F%E6%88%BF%E5%85%AC%E7%A7%AF%E9%87%91'
OUTPUT_FILE = os.path.join('data', 'fangchan_housing_fund.csv')
WORKERS = 10

LIST_ITEM = 'x://div[@class="left-box"]//div[contains(@class, "item-news-top")]'
NEXT_BUTTON = 'x://li[contains(@class, "paginationjs-next")]'
META_BLOCK = 'x://ul[contains(@class, "info-data")]'
CONTENT_BLOCK = 'x://div[contains(@class, "summary-text-p")]'

COLUMNS = [
    'title', 'url', 'city', 'publish_date', 'document_number',
    'issuing_authority', 'effective_date', 'validity_level', 'category', 'content',
]

FIELD_MAP = {
    '城市': 'city',
    '颁发时间': 'publish_date',
    '发文字号': 'document_number',
    '发文机构': 'issuing_authority',
    '实施日期': 'effective_date',
    '效力级别': 'validity_level',
    '类别': 'category',
}


def parse_detail(title, url):
    """Fetch one detail page and return a CSV-ready row (None on failure)."""
    for attempt in (1, 2):
        try:
            page = SessionPage()
            page.get(url, timeout=20)

            meta = {key: '' for key in FIELD_MAP.values()}
            block = page.ele(META_BLOCK, timeout=5)
            if block:
                for li in block.eles('x://li'):
                    label = li.ele('x://em', timeout=0.5)
                    value = li.ele('x://span', timeout=0.5)
                    if not label:
                        continue
                    column = FIELD_MAP.get(label.text.strip().rstrip(':：'))
                    if column:
                        meta[column] = value.text.strip() if value else ''

            if not any(meta.values()):
                logger.warning(f'No metadata found, skipped: {url}')
                return None

            content = ''
            body = page.ele(CONTENT_BLOCK, timeout=5)
            if body:
                paragraphs = [p.text.strip() for p in body.eles('x://p') if p.text.strip()]
                content = '\n'.join(paragraphs) if paragraphs else body.text.strip()

            logger.info(f'  ok: {title[:40]}')
            return [
                title, url, meta['city'], meta['publish_date'],
                meta['document_number'], meta['issuing_authority'],
                meta['effective_date'], meta['validity_level'],
                meta['category'], content,
            ]
        except Exception as error:
            if attempt == 2:
                logger.warning(f'Detail page failed: {url} ({error})')
            time.sleep(1)
    return None


def wait_list_loaded(tab, timeout=60):
    """Wait until the AJAX notice list is rendered and its size stops changing."""
    deadline = time.time() + timeout
    last_count = -1
    while time.time() < deadline:
        count = len(tab.eles(LIST_ITEM))
        if count and count == last_count:
            return count
        last_count = count
        time.sleep(0.4)
    logger.warning('Notice list did not settle in time, parsing what is loaded')
    return max(last_count, 0)


def first_title(tab):
    link = tab.ele(f'{LIST_ITEM}//a', timeout=2)
    return link.text.strip() if link else None


def turn_page(tab):
    """Click "next page". Return False when the last page has been reached."""
    button = tab.ele(NEXT_BUTTON, timeout=2)
    if not button or 'disabled' in (button.attr('class') or ''):
        return False

    before = first_title(tab)
    button.click()

    deadline = time.time() + 15
    while time.time() < deadline:
        time.sleep(0.3)
        current = first_title(tab)
        if current and current != before:
            wait_list_loaded(tab)
            return True
    logger.warning('Next page did not load, stop crawling')
    return False


def save_csv(rows):
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    with open(OUTPUT_FILE, 'w', encoding='utf-8-sig', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    logger.info(f'Saved {len(rows)} rows to {OUTPUT_FILE}')


def main():
    chrome = Chromium(ChromiumOptions().set_load_mode('eager'))
    tab = chrome.new_tab(LIST_URL)
    rows = []
    page = 1
    try:
        while True:
            logger.info(f'===== {CATEGORY} - page {page} =====')
            wait_list_loaded(tab)

            items = []
            for div in tab.eles(LIST_ITEM, timeout=10):
                link = div.ele('x://a')
                if link and link.text.strip() and link.attr('href'):
                    items.append((link.text.strip(), link.attr('href')))
            logger.info(f'{len(items)} notices on this page')

            with ThreadPoolExecutor(max_workers=WORKERS) as pool:
                futures = [pool.submit(parse_detail, title, url) for title, url in items]
                for future in as_completed(futures):
                    row = future.result()
                    if row:
                        rows.append(row)

            if not turn_page(tab):
                logger.info('Last page reached')
                break
            page += 1
    finally:
        tab.close()
        chrome.quit()

    save_csv(rows)


if __name__ == '__main__':
    main()
