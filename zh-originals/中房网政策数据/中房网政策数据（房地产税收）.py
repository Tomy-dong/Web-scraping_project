from DrissionPage import Chromium
from loguru import logger
import csv
import time

class Spider(object):
    def __init__(self):
        self.chrome = Chromium()
        self.tab = self.chrome.latest_tab
        url = 'http://www.fangchan.com/policylist/index.html?q=%E7%A8%8E%E6%94%B6'
        self.tab.get(url)

        self.sum_list = [
            ['名称', '地址', '城市', '颁发时间', '发文字号',
             '发文机构', '实施日期', '效力级别', '类别', '正文']
        ]

    def get_main_html(self):
        div_list = self.tab.eles('x://div[@class="left-box"]//div[@class="item-news-top"]')
        for div in div_list:
            try:
                name = div.ele('x://a').text
                href = div.ele('x://a').attr('href')
                lis = [name, href]
                self.info_parse(href, lis)
            except Exception as e:
                logger.error(f"获取列表项失败: {e}")
                continue  # 跳过当前条目，继续下一个

    def info_parse(self, href, lis):
        new = None
        try:
            # 开新窗口请求链接
            new = self.chrome.new_tab(href)
            # 等待页面加载
            time.sleep(1)

            # --- 核心修改：检测404页面 ---
            # 检测是否为404页面（根据截图中的404提示判断）
            if new.ele('text:您要找的文章不存在') or new.title == '404':
                logger.warning(f"链接 {href} 为404页面，跳过")
                return  # 直接返回，不加入数据

            # 提取地址信息（增加元素存在性判断）
            address_element = new.ele('.top-info-p info-data')
            if not address_element:
                logger.warning(f"链接 {href} 未找到地址信息，跳过")
                return
            address = address_element.text
            new_address = address.split('\n')
            for i in new_address:
                if ':' in i:  # 防止分割报错
                    item = i.split(':', 1)[1]
                    lis.append(item.strip())
                else:
                    lis.append('')  # 没有内容时填空值

            # 提取正文（增加元素存在性判断）
            div_element = new.ele('@class:summary-text')
            if not div_element:
                logger.warning(f"链接 {href} 未找到正文内容，跳过")
                return
            main_body = div_element.text.strip()
            lis.append(main_body)

            # 只有所有关键信息都获取成功才加入列表
            self.sum_list.append(lis)
            logger.info(f"成功爬取: {lis[0]}")

        except Exception as e:
            logger.error(f"解析链接 {href} 时出错: {e}")
        finally:
            # 确保新窗口一定被关闭
            if new:
                new.close()

    def save_csv(self):
        with open('中房网政策数据(房地产税收).csv', 'w', encoding='utf-8-sig', newline='') as f:
            wr = csv.writer(f)
            wr.writerows(self.sum_list)
        logger.info(f"数据已保存，共 {len(self.sum_list)-1} 条有效数据")

    def run(self):
        for _ in range(1):
            print(f'当前页面：{_+1}')
            self.get_main_html()
        self.save_csv()
        # 爬取完成后关闭浏览器
        self.chrome.quit()

if __name__ == '__main__':
    s = Spider()
    s.run()