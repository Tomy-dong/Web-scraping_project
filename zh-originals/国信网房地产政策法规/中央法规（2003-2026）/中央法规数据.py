from DrissionPage import Chromium
from loguru import logger
from concurrent.futures import ThreadPoolExecutor
import csv
import time

class Spider(object):
    # 初始化部分完全保留
    def __init__(self):
        self.chrome = Chromium()
        self.tab = self.chrome.latest_tab
        url = 'https://www.crei.cn/law/index.aspx'
        self.tab.get(url)

        self.sum_list = [
            ['名称', '地址', '颁布日期', '实施日期', '颁布单位', '发文文号', '正文']
        ]

        # 筛选条件（不动）
        # nf_select = self.tab.ele('#r2')
        # nf_select.click()
        nf_option = self.tab.ele('tag:option@@value=2003')
        nf_option.click()
        fg_select = self.tab.ele('#fw')
        fg_select.select(2)
        ipt = self.tab.ele('#key')
        ipt.input('房地产\n')

        self.base_url = "https://www.crei.cn/law/"

    def get_main_html(self):
        """提取当前页所有法规链接并提交线程池"""
        # 等待表格中的至少一行数据出现，超时10秒（避免卡死但确保有数据）
        if not self.tab.wait.ele_displayed('x://table[@border="0"]//tr[not(@style)][1]', timeout=10):
            logger.warning("当前页未检测到法规列表，跳过")
            return

        tr_list = self.tab.eles('x://table[@border="0"]//tr[not(@style)]')
        if not tr_list:
            logger.warning("当前页没有找到法规条目")
            return

        logger.info(f"当前页共找到 {len(tr_list)} 条法规，开始并发爬取详情")
        with ThreadPoolExecutor(20) as t:
            for tr in tr_list:
                a_tag = tr.ele('x:.//a[@class="lawbra"]')
                if not a_tag:
                    continue
                name = a_tag.text.strip()
                href = a_tag.attr('href')
                if href.startswith('http'):
                    full_url = href
                elif href.startswith('//'):
                    full_url = 'https:' + href
                else:
                    full_url = self.base_url + href
                lis = [name, full_url]
                # 提交任务，不等待结果
                t.submit(self.info_parse, full_url, lis)

    def info_parse(self, full_url, lis):
        """详情页解析，完全无等待，快速提取"""
        new_tab = None
        try:
            new_tab = self.chrome.new_tab(full_url)
            # 无等待直接获取元素，不存在则为 None
            publish_date = new_tab.ele('#rq1').text.strip() if new_tab.ele('#rq1') else ''
            carry_date = new_tab.ele('#rq2').text.strip() if new_tab.ele('#rq2') else ''
            dept = new_tab.ele('#dw').text.strip() if new_tab.ele('#dw') else ''
            code = new_tab.ele('#wh').text.strip() if new_tab.ele('#wh') else ''
            content_p_list = new_tab.eles('x://td[@valign="top"]//p')
            content = "\n".join([p.text.strip() for p in content_p_list if p.text.strip()])
            row = lis + [publish_date, carry_date, dept, code, content.strip()]
            self.sum_list.append(row)
            logger.info(row)   # 输出一行数据，表示成功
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
            # 等待页面加载完成，但限制超时时间
            self.tab.wait.load_start(timeout=15)
            # 额外等待一小段时间确保新页面的列表刷新（可选，0.5秒）
            time.sleep(0.5)
            return True
        except Exception as e:
            logger.warning(f"翻页失败: {e}")
            return False

    def save_csv(self):
        with open('国信网中央法规数据.csv', 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerows(self.sum_list)
        logger.info("✅ 数据已保存至 国信网中央法规数据.csv")

    def run(self):
        page_num = 1
        max_pages = 50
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