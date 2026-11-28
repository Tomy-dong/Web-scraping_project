from DrissionPage import Chromium
from loguru import logger
from concurrent.futures import ThreadPoolExecutor
import csv
import time

class Spider(object):
    # 初始化部分（仅设置浏览器、筛选条件）
    def __init__(self):
        self.chrome = Chromium()
        self.tab = self.chrome.latest_tab
        url = 'https://www.crei.cn/law/index.aspx'
        self.tab.get(url)

        self.sum_list = [
            ['名称', '地址', '颁布日期', '实施日期', '颁布单位', '发文文号', '正文']
        ]

        # ---------- 筛选条件 ----------
        # 1. 结束年份 2003
        nf_select = self.tab.ele('#r2')
        nf_select.click()
        nf_option = self.tab.ele('tag:option@@value=2003')
        nf_option.click()

        # 2. 点击“房地产发展与调控”（稳健写法）
        # 等待“房地产发展与调控”文本出现（任意元素）
        self.tab.wait.ele_displayed('x://*[contains(text(), "房地产发展与调控")]', timeout=15)
        # 获取该元素
        target = self.tab.ele('x://*[contains(text(), "房地产发展与调控")]')
        if target:
            target.click()
        else:
            logger.error("未找到")

        self.base_url = "https://www.crei.cn/law/"

    # ---------- 以下方法定义在 __init__ 外部，缩进回退到类级别 ----------
    def get_main_html(self):
        """提取当前页所有法规链接并提交线程池"""
        # 等待表格中的至少一行数据出现
        if not self.tab.wait.ele_displayed('x://table[@border="0"]//tr[not(@style)][1]', timeout=10):
            logger.warning("当前页未检测到法规列表，跳过")
            return

        # 一次性获取所有法规链接元素（避免每个 tr 内部重复查找）
        all_links = self.tab.eles('x://table[@border="0"]//tr[not(@style)]//a[@class="lawbra"]')
        if not all_links:
            logger.warning("当前页没有找到法规链接")
            return

        logger.info(f"当前页共找到 {len(all_links)} 条法规，开始并发爬取详情")

        # 收集任务参数
        task_list = []
        for a_tag in all_links:
            name = a_tag.text.strip()
            href = a_tag.attr('href')
            # 拼接完整 URL
            if href.startswith('http'):
                full_url = href
            elif href.startswith('//'):
                full_url = 'https:' + href
            else:
                full_url = self.base_url + href
            lis = [name, full_url]
            task_list.append((full_url, lis))

        # 统一提交给线程池并发处理
        with ThreadPoolExecutor(10) as t:
            for full_url, lis in task_list:
                t.submit(self.info_parse, full_url, lis)

    def info_parse(self, full_url, lis):
        """详情页解析，完全无等待，快速提取"""
        new_tab = None
        try:
            new_tab = self.chrome.new_tab(full_url)
            publish_date = new_tab.ele('#rq1').text.strip() if new_tab.ele('#rq1') else ''
            carry_date = new_tab.ele('#rq2').text.strip() if new_tab.ele('#rq2') else ''
            dept = new_tab.ele('#dw').text.strip() if new_tab.ele('#dw') else ''
            code = new_tab.ele('#wh').text.strip() if new_tab.ele('#wh') else ''
            content_p_list = new_tab.eles('x://td[@valign="top"]//p')
            content = "\n".join([p.text.strip() for p in content_p_list if p.text.strip()])
            row = lis + [publish_date, carry_date, dept, code, content.strip()]
            self.sum_list.append(row)
            logger.info(row)
        except Exception as e:
            logger.warning(f"详情页爬取失败: {full_url}, 错误: {e}")
        finally:
            if new_tab:
                new_tab.close()

    def next_page(self):
        """点击下一页，返回是否成功"""
        try:
            next_btn = self.tab.ele('x://a/img[@src="/images/button/next1.gif"]/parent::a', timeout=5)
            if not next_btn:
                return False
            next_btn.click(by_js=True)
            self.tab.wait.load_start(timeout=15)
            time.sleep(0.5)   # 短暂等待列表刷新
            return True
        except Exception as e:
            logger.warning(f"翻页失败: {e}")
            return False

    def save_csv(self):
        with open('国信网房地产发展与调控.csv', 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerows(self.sum_list)
        logger.info("✅ 数据已保存至 国信网房地产发展与调控.csv")

    def run(self):
        page_num = 1
        max_pages = 1000
        while page_num <= max_pages:
            logger.info(f"========== 处理第 {page_num} 页 ==========")
            self.get_main_html()
            if not self.next_page():
                logger.info("翻页失败或已无下一页，停止爬取")
                break
            page_num += 1
        self.save_csv()

if __name__ == '__main__':
    spider = Spider()
    spider.run()