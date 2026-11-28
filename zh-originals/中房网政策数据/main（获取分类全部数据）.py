from DrissionPage import Chromium  # 飘红但不报错
from loguru import logger
from concurrent.futures import ThreadPoolExecutor
import csv
import time


class Spider(object):
    # 初始化方法 实例化类对象的时候 会执行一次
    # 这里面一般放一些公共资源 比如headers 总的数据容器
    def __init__(self):
        # 创建出来浏览器对象   实例化类对象
        self.chrome = Chromium()
        # 获取窗口
        self.tab = self.chrome.latest_tab
        url = 'http://www.fangchan.com/policy/'
        self.tab.get(url)

        # === 修改区1：把总数据容器移到分类循环里，每个分类单独存 ===
        # self.sum_list = [
        #     ['名称', '地址', '城市', '颁发时间', '发文字号',
        #      '发文机构', '实施日期', '效力级别', '类别', '正文']
        # ]

    # 发起第一次请求(主页面分类抓取)
    def get_main_html1(self):
        # 推荐写法：包含 lb-zw-zi 这个类的 li 都能匹配到
        li_list = self.tab.eles('x://ul[@class="lb-zw"]//li[contains(@class, "lb-zw-zi")]')
        for idx, li in enumerate(li_list):
            # 获取分类名称（用于文件名）
            category_name = li.text.strip()
            logger.info(f"===== 开始爬取分类：{category_name} =====")

            # 点击进入分类页面
            li.click()
            # time.sleep(1)  # 等待页面加载

            # === 修改区2：每个分类单独初始化数据容器 ===
            self.category_data = [
                ['名称', '地址', '城市', '颁发时间', '发文字号',
                 '发文机构', '实施日期', '效力级别', '类别', '正文']
            ]

            # === 修改区3：调用翻页爬取方法，爬取当前分类所有页 ===
            self.get_all_pages(category_name, idx)

    # === 修改区4：新增翻页爬取方法，处理每个分类的多页数据 ===
    def get_all_pages(self, category_name, idx):
        # 1.从当前页面拿到要打开的链接 href
        href = self.tab.eles('x://div[@class="right-zw"]//div[@class="ckgd"]/a')[idx].attr("href")
        # 2.在浏览器里新建一个标签页，并打开 href 这个链接。
        self.chrome.new_tab(href)
        while True:
            # 发起第二次请求(当前页的政策文件列表)
            # 3.获取刚才新建的、最新打开的那个标签页对象。拿到这个新标签页，后面所有操作都在这个新页面上执行
            detail_tab = self.chrome.latest_tab
            # 4.在新标签页里解析数据、翻页
            self.get_main_html2(detail_tab)

            # 尝试点击下一页
            try:
                # 修复定位问题：去掉多余空格，用更稳定的定位方式
                next_btn = detail_tab.ele('.paginationjs-next J-paginationjs-next ')
                if not next_btn:
                    logger.info("已到最后一页，无下一页按钮")
                    break
                next_btn.click()
                time.sleep(0.3)  # 等待翻页加载
            except Exception as e:
                logger.info(f"翻页失败，结束当前分类爬取：{e}")
                break

        # 爬完所有页后保存当前分类的数据
        self.save_csv(category_name)
        detail_tab.close()

    # 发起第二次请求(每一分类的详情政策文件列表)
    def get_main_html2(self, detail_tab):
        # 推荐写法：包含 lb-zw-zi 这个类的 li 都能匹配到
        # === 修改区5：修正元素定位（根据你截图里的item-news-top调整） ===
        # 等待详情页加载
        div_list = detail_tab.eles('x://div[@class="left-box"]//div[contains(@class, "item-news-top")]')
        logger.info(f"当前页共 {len(div_list)} 条数据")

        with ThreadPoolExecutor(10) as t:
            for div in div_list:
                name = div.ele('x://a').text
                href = div.ele('x://a').attr('href')
                lis = [name, href]
                t.submit(self.info_parse, href, lis)


    # 发起第三次请求(每一条政策文件的详细信息)
    # === 修改区：原get_main_html3逻辑重复，合并到get_main_html2中，这里注释 ===
    # def get_main_html3(self):
    #     div_list = self.tab.eles('x://div[@class="lb-zw"]//div[@class="item-news-top"]')
    #     with ThreadPoolExecutor(10) as t:
    #         for div in div_list:
    #             name = div.ele('x://a').text
    #             href = div.ele('x://a').attr('href')
    #             lis = [name, href]
    #             t.submit(self.info_parse, href, lis)
    #     try:
    #         self.tab.ele('.paginationjs-next J-paginationjs-next ').click(by_js=True)
    #     except:
    #         pass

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
        # === 修改区6：数据添加到当前分类的容器中 ===
        self.category_data.append(lis)
        logger.info(lis)
        new.close()  # 关闭新窗口

    # === 修改区7：修改保存方法，按分类名称命名文件 ===
    def save_csv(self, category_name):
        # 文件名去掉特殊字符，避免保存失败
        safe_name = category_name.replace('/', '_').replace('\\', '_').replace(':', '_')
        file_path = f'{safe_name}政策数据.csv'

        with open(file_path, 'w', encoding='utf-8-sig', newline='') as f:
            wr = csv.writer(f)
            wr.writerows(self.category_data)
        logger.info(f"===== 分类 {category_name} 的数据已保存到 {file_path} =====")

    def run(self):
        self.get_main_html1()
        logger.info("===== 所有分类爬取完成 =====")


# 实例化类对象 并且将类对象赋值给s
if __name__ == '__main__':
    s = Spider()
    s.run()