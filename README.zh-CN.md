# 中国房地产政策法规爬虫

[English](README.md) | 简体中文

一套小型爬虫工具，从两个公开数据源采集**中国房地产政策法规**，并按 CSV 结构化保存，
可直接用于文本分析、政策比对或计量研究。

| 数据源 | 站点 | 采集内容 |
| --- | --- | --- |
| 中房网 | `fangchan.com/policy/` | 站内全部政策分类：国家与地方的通知、规定、办法 |
| 国信房地产信息网（CREI） | `crei.cn/law/` | 中央 / 地方法规，以及 5 个专题分类，起始年份 2003 |

## 重点：一次性全部爬取模板

[`fangchan_all_in_one.py`](fangchan_all_in_one.py) 一次运行即可爬完 `fangchan.com`
的**全部**政策分类，是最值得先读的文件：

```mermaid
flowchart LR
    A[政策首页<br/>自动识别分类] --> B[分类列表页<br/>浏览器 + AJAX 翻页]
    B --> C[详情页<br/>SessionPage 线程池]
    C --> D[每个分类一个 CSV<br/>UTF-8 带 BOM]
```

执行流程：

1. **分类识别** —— 打开 `http://www.fangchan.com/policy/`，读取 24 个分类标签，
   并让每个分类与其列表页 URL 一一对应。
2. **翻页** —— 列表与分页器都是 JavaScript 渲染的，因此用一个真实浏览器标签页逐页
   抓取（每页 40 条）。翻页成功的判断依据是首条标题发生变化，分页器消失即视为最后一页。
3. **详情页** —— 详情页是静态 HTML，改用轻量 `SessionPage` 放进线程池并发抓取，
   速度比逐条开浏览器标签页快一个数量级。
4. **存储** —— 每个分类输出一个 CSV，编码为 UTF-8 带 BOM，Excel 打开中文不乱码。

调试选择器时可以先跑一个小样本：

```bash
python fangchan_all_in_one.py                          # 全量爬取
python fangchan_all_in_one.py --limit 2 --max-pages 1  # 前 2 个分类、每个只抓第 1 页
python fangchan_all_in_one.py --out data --workers 10
```

| 参数 | 默认值 | 含义 |
| --- | --- | --- |
| `--out` | `data` | 输出目录 |
| `--workers` | `10` | 详情页并发数 |
| `--max-pages` | 全部 | 每个分类最多抓多少页 |
| `--limit` | 全部 | 只抓前 N 个分类 |

## 目录结构

```
.
├── fangchan_all_in_one.py          # 一次性全部爬取模板：一次运行抓完全部分类
├── fangchan/                       # 单分类版本
│   ├── fangchan_comprehensive_rules.py   房地产综合规定
│   ├── fangchan_credit.py                房地产信贷
│   ├── fangchan_housing_fund.py          住房公积金（关键词搜索页）
│   └── fangchan_tax.py                   房地产税收（关键词搜索页）
├── crei/                           # 国信网法规
│   ├── crei_central.py                   中央法规
│   ├── crei_local.py                     地方法规
│   ├── crei_development_regulation.py    房地产发展与调控
│   ├── crei_housing_rental.py            住房租赁
│   ├── crei_affordable_housing.py        保障房
│   ├── crei_market_management.py         房地产市场管理
│   └── crei_rectification.py             房地产整治
└── zh-originals/                   # 原始中文注释版本，作为备份保留
```

`fangchan/` 下的四个文件是同一条流水线的单分类版本，用于只刷新某个分类而不影响其他数据。

## 安装

需要 Python 3.9+ 以及本机已安装的 Chrome / Edge（DrissionPage 直接驱动本机浏览器）。

```bash
pip install -r requirements.txt
```

## 使用

```bash
# 中房网全部分类
python fangchan_all_in_one.py

# 只抓某个分类
python fangchan/fangchan_comprehensive_rules.py

# 国信网法规（脚本会先在浏览器里设置筛选条件）
python crei/crei_development_regulation.py
```

## 输出

文件写入 `data/`（已被 git 忽略）。表头为英文，与站点字段的对应关系写在各脚本开头的
`FIELD_MAP` 中。

`fangchan` 数据源：

| 列名 | 对应站点字段 |
| --- | --- |
| `title` | 通知标题 |
| `url` | 详情页链接 |
| `city` | 城市 |
| `publish_date` | 颁发时间 |
| `document_number` | 发文字号 |
| `issuing_authority` | 发文机构 |
| `effective_date` | 实施日期 |
| `validity_level` | 效力级别 |
| `category` | 类别 |
| `content` | 正文，段落之间用 `\n` 连接 |

`crei` 数据源：`title`、`url`、`publish_date`、`effective_date`、`issuing_authority`、
`document_number`、`content`。

## 说明与限制

- 选择器对应两个站点当前的页面结构。站点改版时，只需修改各文件顶部的 XPath 常量。
- 部分通知以扫描图片发布，其 `content` 字段为空属于正常情况，需要 OCR 才可提取。
- `crei.cn` 仅在部分网络环境下可访问，且法规首页只支持 HTTPS。脚本同时假定其筛选表单
  结构不变。
- 爬虫保持克制：列表只用一个浏览器标签页，详情走小规模线程池，不做重试风暴。请保持
  这一策略，并在全量运行前确认对方的服务条款。

## 致谢

基于 [DrissionPage](https://github.com/g1879/DrissionPage) 与
[loguru](https://github.com/Delgan/loguru) 构建。

## 许可协议

[MIT](LICENSE)
