from DrissionPage import Chromium  # 飘红但不报错
from loguru import logger
from concurrent.futures import ThreadPoolExecutor
import csv

class Spider(object):
    # 初始化方法 实例化类对象的时候 会执行一次
    # 这里面一般放一些公共资源 比如headers 总的数据容器
    def __init__(self):
        # 创建出来浏览器对象   实例化类对象
        self.chrome = Chromium()
        # 获取窗口
        self.tab = self.chrome.latest_tab
        url = 'http://www.fangchan.com/policy/28/index.html'
        self.tab.get(url)

        self.sum_list = [
            ['名称', '地址', '城市', '颁发时间', '发文字号',
             '发文机构', '实施日期', '效力级别', '类别', '正文']
        ]

    # 发起第一次请求
    def get_main_html(self):
        div_list = self.tab.eles('x://div[@class="left-box"]//div[@class="item-news-top"]')
        with ThreadPoolExecutor(20) as t:
            for div in div_list:
                name = div.ele('x://a').text
                href = div.ele('x://a').attr('href')
                lis = [name, href]
                # info_parse(href, lis)
                t.submit(self.info_parse, href, lis)
        self.tab.ele('.paginationjs-next J-paginationjs-next ').click(by_js=True)

    def info_parse(self, href, lis):
        # 开新窗口 请求href链接
        new = self.chrome.new_tab(href)
        # 定位地址标签 获取文本
        address = new.ele('.top-info-p info-data').text
        new_address = address.split('\n')
        for i in new_address:
            # 按冒号分割，取分割后的第二个元素（即冒号后面的内容）
            item = i.split(':', 1)[1]  # 1表示只分割1次，避免内容里有冒号的情况
            lis.append(item)
            # print(item)
        # logger.info(lis)
        # self.sum_list.append(lis)
        # 在info_parse里加
        div_element = new.ele('.summary-text-p')
        # print("元素HTML：", div_element.html)   # 打印整个div的HTML，确认元素存在
        # print("元素文本：", div_element.text)   # 打印提取到的文本
        main_body = div_element.text
        # print(main_body)
        lis.append(main_body)
        self.sum_list.append(lis)
        logger.info(lis)
        new.close()  # 关闭新窗口

    def save_csv(self):
        with open('房地产综合规定数据.csv', 'w', encoding='utf-8-sig', newline='') as f:
            # 第一步 创建一个csv写入对象  接收参数为文件对象
            wr = csv.writer(f)
            # 第二步 写入数据
            wr.writerows(self.sum_list)

    # 调度类当中的函数
    def run(self):
        for _ in range(2):
            print(f'当前页面：{_}')
            self.get_main_html()
        self.save_csv()

# 实例化类对象 并且将类对象赋值给s
s = Spider()
s.run()