"""Crawl the 保障房 (affordable housing) regulations of crei.cn (from 2003 on).

The site shows a search form on the law index page. The year filter and the
regulation category are selected through the browser, then every list page is
walked and the detail pages are parsed in a thread pool.

Output: data/crei_affordable_housing.csv
"""

import csv
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from DrissionPage import Chromium, ChromiumOptions
from loguru import logger

CATEGORY = '保障房'
START_YEAR = '2003'
MAX_PAGES = 1000
OUTPUT_FILE = os.path.join('data', 'crei_affordable_housing.csv')

INDEX_URL = 'https://www.crei.cn/law/index.aspx'
BASE_URL = 'https://www.crei.cn/law/'

COLUMNS = ['title', 'url', 'publish_date', 'effective_date',
           'issuing_authority', 'document_number', 'content']


class CreiSpider:
    def __init__(self):
        self.chrome = Chromium(ChromiumOptions().set_load_mode('eager'))
        self.tab = self.chrome.latest_tab
        self.tab.get(INDEX_URL)
        self.rows = []
        self.apply_filters()

    def apply_filters(self):
        """Select the start year and the regulation category."""
        year_select = self.tab.ele('#r2')
        year_select.click()
        self.tab.ele(f'tag:option@@value={START_YEAR}').click()

        # The category link is a plain text link inside the filter panel.
        self.tab.wait.ele_displayed(f'x://*[contains(text(), "{CATEGORY}")]', timeout=15)
        target = self.tab.ele(f'x://*[contains(text(), "{CATEGORY}")]')
        if not target:
            logger.error(f'Category link not found: {CATEGORY}')
            return
        target.click()

    def parse_list_page(self):
        """Collect every regulation link of the current list page and parse them."""
        if not self.tab.wait.ele_displayed('x://table[@border="0"]//tr[not(@style)][1]', timeout=10):
            logger.warning('No regulation list on this page, skipped')
            return

        links = self.tab.eles('x://table[@border="0"]//tr[not(@style)]//a[@class="lawbra"]')
        if not links:
            logger.warning('No regulation link found on this page')
            return

        logger.info(f'{len(links)} regulations on this page')
        tasks = []
        for link in links:
            title = link.text.strip()
            href = link.attr('href') or ''
            if href.startswith('http'):
                url = href
            elif href.startswith('//'):
                url = 'https:' + href
            else:
                url = BASE_URL + href
            tasks.append((title, url))

        with ThreadPoolExecutor(max_workers=10) as pool:
            futures = [pool.submit(self.parse_detail, title, url) for title, url in tasks]
            for future in as_completed(futures):
                row = future.result()
                if row:
                    self.rows.append(row)

    def parse_detail(self, title, url):
        """Read the metadata and the body text of one regulation page."""
        tab = None
        try:
            tab = self.chrome.new_tab(url)
            publish_date = tab.ele('#rq1', timeout=5)
            effective_date = tab.ele('#rq2', timeout=5)
            authority = tab.ele('#dw', timeout=5)
            document_number = tab.ele('#wh', timeout=5)

            paragraphs = tab.eles('x://td[@valign="top"]//p')
            content = '\n'.join(p.text.strip() for p in paragraphs if p.text.strip())

            row = [
                title, url,
                publish_date.text.strip() if publish_date else '',
                effective_date.text.strip() if effective_date else '',
                authority.text.strip() if authority else '',
                document_number.text.strip() if document_number else '',
                content.strip(),
            ]
            logger.info(f'  ok: {title[:40]}')
            return row
        except Exception as error:
            logger.warning(f'Detail page failed: {url} ({error})')
            return None
        finally:
            if tab:
                tab.close()

    def turn_page(self):
        """Click "next page". Return False when there is no next page."""
        try:
            button = self.tab.ele('x://a/img[@src="/images/button/next1.gif"]/parent::a', timeout=5)
            if not button:
                return False
            button.click(by_js=True)
            self.tab.wait.load_start(timeout=15)
            time.sleep(0.5)  # give the list a moment to refresh
            return True
        except Exception as error:
            logger.warning(f'Next page failed: {error}')
            return False

    def save_csv(self):
        os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
        with open(OUTPUT_FILE, 'w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file)
            writer.writerow(COLUMNS)
            writer.writerows(self.rows)
        logger.info(f'Saved {len(self.rows)} rows to {OUTPUT_FILE}')

    def run(self):
        page = 1
        while page <= MAX_PAGES:
            logger.info(f'===== {CATEGORY} - page {page} =====')
            self.parse_list_page()
            if not self.turn_page():
                logger.info('Last page reached')
                break
            page += 1
        self.save_csv()

    def close(self):
        self.chrome.quit()


if __name__ == '__main__':
    spider = CreiSpider()
    try:
        spider.run()
    finally:
        spider.close()
