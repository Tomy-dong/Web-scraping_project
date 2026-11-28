# China Real Estate Policy Crawler

English | [简体中文](README.zh-CN.md)

A small crawler toolkit that collects **Chinese real-estate policy documents** from two
public sources and stores them as structured CSV files, ready for text analysis,
policy-diff research or econometric work.

| Source | Site | What is collected |
| --- | --- | --- |
| 中房网 (China Real Estate Network) | `fangchan.com/policy/` | Every policy category of the site: national and local notices, regulations and rules |
| 国信房地产信息网 (CREI) | `crei.cn/law/` | Central / local regulations and five topic filters, from 2003 onwards |

## Highlight: the one-shot template

[`fangchan_all_in_one.py`](fangchan_all_in_one.py) crawls **all** policy categories of
`fangchan.com` in a single run. It is the file worth reading first:

```mermaid
flowchart LR
    A[Policy home page<br/>discover categories] --> B[Category list<br/>browser + AJAX pagination]
    B --> C[Detail pages<br/>SessionPage thread pool]
    C --> D[One CSV per category<br/>UTF-8 with BOM]
```

How it works:

1. **Category discovery** — opens `http://www.fangchan.com/policy/`, reads the 24 category
   tabs and pairs each one with the URL of its list page.
2. **Pagination** — the notice list and its pager are rendered by JavaScript, so one real
   browser tab walks the pages (40 notices per page). The next page is detected by waiting
   for the first title to change, and the crawl stops when the pager disappears.
3. **Detail pages** — detail pages are plain HTML, so they are fetched with lightweight
   `SessionPage` sessions inside a thread pool. This is roughly an order of magnitude
   faster than opening a browser tab per notice.
4. **Storage** — one CSV per category, encoded as UTF-8 with BOM so Excel opens Chinese
   text without garbling.

It can also be limited to a sample, which is handy while adapting the selectors:

```bash
python fangchan_all_in_one.py                          # crawl everything
python fangchan_all_in_one.py --limit 2 --max-pages 1  # first 2 categories, first page
python fangchan_all_in_one.py --out data --workers 10
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--out` | `data` | output directory |
| `--workers` | `10` | concurrent detail-page requests |
| `--max-pages` | all | pages per category |
| `--limit` | all | only the first N categories |

## Repository layout

```
.
├── fangchan_all_in_one.py          # one-shot template: every category, one run
├── fangchan/                       # single-category editions
│   ├── fangchan_comprehensive_rules.py   房地产综合规定
│   ├── fangchan_credit.py                房地产信贷
│   ├── fangchan_housing_fund.py          住房公积金 (keyword search)
│   └── fangchan_tax.py                   房地产税收 (keyword search)
├── crei/                           # CREI regulations
│   ├── crei_central.py                   中央法规
│   ├── crei_local.py                     地方法规
│   ├── crei_development_regulation.py    房地产发展与调控
│   ├── crei_housing_rental.py            住房租赁
│   ├── crei_affordable_housing.py        保障房
│   ├── crei_market_management.py         房地产市场管理
│   └── crei_rectification.py             房地产整治
└── zh-originals/                   # original Chinese-commented scripts, kept as a backup
```

The four files in `fangchan/` are single-category editions of the same pipeline; they are
useful when a category has to be refreshed without touching the others.

## Installation

Python 3.9+ and a local Chrome / Edge installation are required (DrissionPage drives the
installed browser).

```bash
pip install -r requirements.txt
```

## Usage

```bash
# all fangchan.com categories
python fangchan_all_in_one.py

# one category only
python fangchan/fangchan_comprehensive_rules.py

# CREI regulations (select the filters in the browser first)
python crei/crei_development_regulation.py
```

## Output

Files are written to `data/` (ignored by git). Headers are in English; the source labels
are mapped in `FIELD_MAP` at the top of each script.

`fangchan` sources:

| Column | Source field |
| --- | --- |
| `title` | notice title |
| `url` | detail page URL |
| `city` | 城市 |
| `publish_date` | 颁发时间 |
| `document_number` | 发文字号 |
| `issuing_authority` | 发文机构 |
| `effective_date` | 实施日期 |
| `validity_level` | 效力级别 |
| `category` | 类别 |
| `content` | article body, paragraphs joined by `\n` |

`crei` sources: `title`, `url`, `publish_date`, `effective_date`, `issuing_authority`,
`document_number`, `content`.

## Notes and limitations

- The selectors follow the current page structure of both sites. If the sites are
  redesigned, the XPath constants at the top of each file are the only place to fix.
- Some notices are published as scanned images, so their `content` field is legitimately
  empty; OCR would be a separate step.
- `crei.cn` is only reachable from some networks, and it serves the law index over HTTPS
  only. Scripts there also assume the filter form is unchanged.
- The crawlers are single-purpose and polite: one browser tab for the lists, a small thread
  pool for details, no retry storm. Please keep it that way and check each site's terms of
  use before running a full crawl.

## Acknowledgments

Built with [DrissionPage](https://github.com/g1879/DrissionPage) and
[loguru](https://github.com/Delgan/loguru).

## License

[MIT](LICENSE)
