"""One-shot crawler template for the whole policy section of fangchan.com.

Pipeline
--------
1. Open http://www.fangchan.com/policy/ and discover every policy category
   (category name + the list page URL of that category).
2. Walk the paginated list of each category with a real browser, because the
   list and the pagination are rendered by JavaScript (40 notices per page).
3. Parse every detail page concurrently with lightweight sessions: the detail
   pages are plain HTML, so no browser is needed there.
4. Save one CSV per category (UTF-8 with BOM, so Excel opens it correctly).

Usage
-----
    python fangchan_all_in_one.py                  # crawl everything
    python fangchan_all_in_one.py --limit 2 --max-pages 1 --out sample_out

Design notes
------------
* Only one browser tab is used for the lists, so the crawl stays light on memory.
* Detail pages are fetched in a thread pool, which is roughly 20x faster than
  opening one browser tab per notice.
"""

import argparse
import csv
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from DrissionPage import Chromium, ChromiumOptions, SessionPage
from loguru import logger

HOME_URL = 'http://www.fangchan.com/policy/'

# Selectors of the category list on the home page
CATEGORY_TABS = 'x://ul[@class="lb-zw"]/li[contains(@class, "lb-zw-zi")]'
CATEGORY_LINKS = 'x://div[@class="right-zw"]//div[@class="ckgd"]/a'

# Selectors of a category page
LIST_ITEM = 'x://div[@class="left-box"]//div[contains(@class, "item-news-top")]'
NEXT_BUTTON = 'x://li[contains(@class, "paginationjs-next")]'

# Selectors of a detail page
META_BLOCK = 'x://ul[contains(@class, "info-data")]'
CONTENT_BLOCK = 'x://div[contains(@class, "summary-text-p")]'

# CSV header
COLUMNS = [
    'title', 'url', 'city', 'publish_date', 'document_number',
    'issuing_authority', 'effective_date', 'validity_level', 'category', 'content',
]

# Metadata labels printed on the detail page -> CSV column names
FIELD_MAP = {
    '城市': 'city',
    '颁发时间': 'publish_date',
    '发文字号': 'document_number',
    '发文机构': 'issuing_authority',
    '实施日期': 'effective_date',
    '效力级别': 'validity_level',
    '类别': 'category',
}


def clean_filename(name):
    """Replace characters that are not allowed in a file name."""
    return re.sub(r'[\\/:*?"<>|]', '_', name).strip()


def parse_meta(page):
    """Read the metadata block (city, dates, document number ...) of a detail page."""
    meta = {key: '' for key in FIELD_MAP.values()}
    block = page.ele(META_BLOCK, timeout=5)
    if not block:
        return meta
    for li in block.eles('x://li'):
        label = li.ele('x://em', timeout=0.5)
        value = li.ele('x://span', timeout=0.5)
        if not label:
            continue
        column = FIELD_MAP.get(label.text.strip().rstrip(':：'))
        if column:
            meta[column] = value.text.strip() if value else ''
    return meta


def parse_content(page):
    """Join all paragraphs of the article body with line breaks."""
    block = page.ele(CONTENT_BLOCK, timeout=5)
    if not block:
        return ''
    paragraphs = [p.text.strip() for p in block.eles('x://p') if p.text.strip()]
    return '\n'.join(paragraphs) if paragraphs else block.text.strip()


class FangchanSpider:
    """Crawl every policy category of fangchan.com in a single run."""

    def __init__(self, out_dir='data', workers=10, max_pages=None):
        # Only wait for the DOM, the notice list is loaded afterwards by AJAX.
        self.chrome = Chromium(ChromiumOptions().set_load_mode('eager'))
        self.out_dir = out_dir
        self.workers = workers
        self.max_pages = max_pages  # None means "all pages"
        os.makedirs(out_dir, exist_ok=True)

    # ------------------------------------------------------------------ lists
    def discover_categories(self, tab):
        """Return [(category_name, list_page_url), ...] in the order shown on the page."""
        tabs = tab.eles(CATEGORY_TABS)
        links = tab.eles(CATEGORY_LINKS)
        logger.info(f'Found {len(tabs)} category tabs and {len(links)} list links')

        categories = []
        for index, li in enumerate(tabs):
            name = li.text.strip()
            url = links[index].attr('href') if index < len(links) else None
            if not name or not url:
                logger.warning(f'Skipped category #{index}: name={name!r} url={url!r}')
                continue
            categories.append((name, url))
        return categories

    @staticmethod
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

    def parse_page(self, tab):
        """Parse one list page and fetch all its detail pages concurrently."""
        self.wait_list_loaded(tab)
        items = []
        for div in tab.eles(LIST_ITEM, timeout=10):
            link = div.ele('x://a')
            if not link:
                continue
            title, url = link.text.strip(), link.attr('href')
            if title and url:
                items.append((title, url))

        logger.info(f'  {len(items)} notices on this page')
        if not items:
            return []

        rows = []
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            futures = [pool.submit(self.parse_detail, title, url) for title, url in items]
            for future in as_completed(futures):
                row = future.result()
                if row:
                    rows.append(row)
        return rows

    def turn_page(self, tab):
        """Click "next page". Return False when the last page has been reached."""
        button = tab.ele(NEXT_BUTTON, timeout=2)
        if not button:
            logger.info('  last page reached')
            return False
        if 'disabled' in (button.attr('class') or ''):
            logger.info('  next button disabled, last page reached')
            return False

        first_before = self.first_title(tab)
        button.click()

        # The list is reloaded through AJAX: wait until the first title changes.
        deadline = time.time() + 15
        while time.time() < deadline:
            time.sleep(0.3)
            first_now = self.first_title(tab)
            if first_now and first_now != first_before:
                self.wait_list_loaded(tab)
                return True
        logger.warning('  next page did not load, stop this category')
        return False

    @staticmethod
    def first_title(tab):
        """Title of the first notice on the current list page."""
        link = tab.ele(f'{LIST_ITEM}//a', timeout=2)
        return link.text.strip() if link else None

    def crawl_category(self, name, url):
        """Crawl all pages of one category and return the collected rows."""
        tab = self.chrome.new_tab(url)
        rows = []
        page = 1
        try:
            while True:
                logger.info(f'Page {page} of "{name}"')
                rows.extend(self.parse_page(tab))
                if self.max_pages and page >= self.max_pages:
                    break
                if not self.turn_page(tab):
                    break
                page += 1
        finally:
            tab.close()
        return rows

    # ---------------------------------------------------------------- details
    def parse_detail(self, title, url):
        """Fetch one detail page with a lightweight session and build a CSV row."""
        for attempt in (1, 2):
            try:
                page = SessionPage()
                page.get(url, timeout=20)
                meta = parse_meta(page)
                if not any(meta.values()):
                    logger.warning(f'No metadata found, skipped: {url}')
                    return None
                row = [
                    title, url, meta['city'], meta['publish_date'],
                    meta['document_number'], meta['issuing_authority'],
                    meta['effective_date'], meta['validity_level'],
                    meta['category'], parse_content(page),
                ]
                logger.info(f'  ok: {title[:40]}')
                return row
            except Exception as error:
                if attempt == 2:
                    logger.warning(f'Detail page failed: {url} ({error})')
                    return None
                time.sleep(1)
        return None

    # ----------------------------------------------------------------- output
    def save_csv(self, name, rows):
        """Write one CSV per category."""
        path = os.path.join(self.out_dir, f'{clean_filename(name)}.csv')
        with open(path, 'w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file)
            writer.writerow(COLUMNS)
            writer.writerows(rows)
        logger.info(f'Saved {len(rows)} rows to {path}')

    def run(self, limit=None):
        """Entry point: category discovery, crawling and saving."""
        home = self.chrome.latest_tab
        home.get(HOME_URL)
        categories = self.discover_categories(home)
        if limit:
            categories = categories[:limit]

        for index, (name, url) in enumerate(categories, start=1):
            logger.info(f'===== [{index}/{len(categories)}] {name} =====')
            try:
                rows = self.crawl_category(name, url)
            except Exception as error:
                logger.error(f'Category failed: {name} ({error})')
                continue
            self.save_csv(name, rows)

        logger.info('All categories finished')

    def close(self):
        self.chrome.quit()


def main():
    parser = argparse.ArgumentParser(description='Crawl all fangchan.com policy categories')
    parser.add_argument('--out', default='data', help='output directory (default: data)')
    parser.add_argument('--workers', type=int, default=10, help='concurrent detail requests (default: 10)')
    parser.add_argument('--max-pages', type=int, default=None, help='pages per category, default all')
    parser.add_argument('--limit', type=int, default=None, help='only the first N categories, for a quick test')
    args = parser.parse_args()

    spider = FangchanSpider(out_dir=args.out, workers=args.workers, max_pages=args.max_pages)
    try:
        spider.run(limit=args.limit)
    finally:
        spider.close()


if __name__ == '__main__':
    main()
