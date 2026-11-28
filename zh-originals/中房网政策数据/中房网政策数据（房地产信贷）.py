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
        url = 'http://www.fangchan.com/policy/33/index.html'
        self.tab.get(url)

        self.sum_list = [
            ['名称', '地址', '城市', '颁发时间', '发文字号',
             '发文机构', '实施日期', '效力级别', '类别', '正文']
        ]

    # 发起第一次请求
    # 发起第一次请求
    def get_main_html(self):
        div_list = self.tab.eles('x://div[@class="left-box"]//div[@class="item-news-top"]')
        with ThreadPoolExecutor(10) as t:
            for div in div_list:
                name = div.ele('x://a').text
                href = div.ele('x://a').attr('href')
                lis = [name, href]
                # info_parse(href, lis)
                t.submit(self.info_parse, href, lis)
        # 只加了try-except，找不到下一页就跳过，不报错
        try:
            self.tab.ele('.paginationjs-next J-paginationjs-next ').click(by_js=True)
        except:
            pass

    def info_parse(self, href, lis):
        # 开新窗口 请求href链接
        new = self.chrome.new_tab(href)
        # 定位地址标签 获取文本
        try:
            address = new.ele('.summary-text').text
        except Exception as e:
            logger.warning(f"链接 {href} 未找到目标元素，跳过该条数据")
            new.close()
            return

        new_address = address.split('\n')

        # 先初始化需要的字段，避免空数据报错
        city = ''
        publish_time = ''
        doc_number = ''
        publish_org = ''
        implement_date = ''
        effect_level = ''
        category = ''
        main_body = ''

        # 先处理带冒号的字段
        for i in new_address:
            # 跳过空行
            if not i.strip():
                continue
            # 处理有冒号的行
            if ':' in i:
                key, value = i.split(':', 1)
                key = key.strip()
                value = value.strip()
                # 匹配对应字段
                if key == '城市':
                    city = value
                elif key == '颁发时间':
                    publish_time = value
                elif key == '发文字号':
                    doc_number = value
                elif key == '发文机构':
                    publish_org = value
                elif key == '实施日期':
                    implement_date = value
                elif key == '效力级别':
                    effect_level = value
                elif key == '类别':
                    category = value
            else:
                # 没有冒号的行，统一作为正文内容拼接
                main_body += i.strip() + '\n'

        # 按你表头的顺序拼接数据
        lis.extend([city, publish_time, doc_number, publish_org,
                    implement_date, effect_level, category, main_body.strip()])
        self.sum_list.append(lis)
        logger.info(lis)
        new.close()  # 关闭新窗口

    def save_csv(self):
        with open('中房网政策数据(房地产信贷).csv', 'w', encoding='utf-8-sig', newline='') as f:
            # 第一步 创建一个csv写入对象  接收参数为文件对象
            wr = csv.writer(f)
            # 第二步 写入数据
            wr.writerows(self.sum_list)

    # 调度类当中的函数
    def run(self):
        for _ in range(13):
            print(f'当前页面：{_+1}')
            self.get_main_html()
        self.save_csv()

# 实例化类对象 并且将类对象赋值给s
s = Spider()
s.run()