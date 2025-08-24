#!/usr/bin/env python3
"""
QQ空间说说导出工具
用于导出自己QQ空间中的说说数据
"""

import json
import csv
import time
import os
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException


class QQSpaceExporter:
    def __init__(self):
        self.driver = None
        self.wait = None
        self.data = []
        
    def setup_driver(self):
        """初始化浏览器驱动"""
        chrome_options = Options()
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_argument('--disable-web-security')
        chrome_options.add_argument('--allow-running-insecure-content')
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        
        try:
            # 使用webdriver-manager自动管理ChromeDriver
            from selenium.webdriver.chrome.service import Service
            from webdriver_manager.chrome import ChromeDriverManager
            
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
        except ImportError:
            # 如果没有webdriver-manager，尝试使用系统PATH中的ChromeDriver
            print("建议安装 webdriver-manager: pip install webdriver-manager")
            self.driver = webdriver.Chrome(options=chrome_options)
        
        self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        self.wait = WebDriverWait(self.driver, 10)
        
    def login_qq(self):
        """登录QQ空间"""
        try:
            self.driver.get("https://qzone.qq.com/")
            print("请在浏览器中手动完成登录...")
            
            input("登录完成后按Enter键继续...")
            
            if "qzone.qq.com" not in self.driver.current_url:
                raise Exception("登录失败，当前页面不在QQ空间")
                
            print("登录成功！")
            return True
            
        except Exception as e:
            print(f"登录出错: {e}")
            return False
    
    def extract_shuoshuo_data(self):
        """提取说说数据"""
        print("开始提取说说数据...")
        
        try:
            # 首先尝试直接访问说说页面
            base_url = self.driver.current_url.rstrip('/')
            shuoshuo_url = f"{base_url}/311"
            
            print(f"访问说说页面: {shuoshuo_url}")
            self.driver.get(shuoshuo_url)
            time.sleep(5)
            
            # 检查是否有iframe，QQ空间通常使用iframe
            iframes = self.driver.find_elements(By.TAG_NAME, "iframe")
            print(f"发现 {len(iframes)} 个iframe")
            
            found_data = False
            
            # 先尝试在主页面查找
            if self.try_extract_from_current_page():
                found_data = True
            
            # 如果主页面没有数据，尝试进入iframe
            if not found_data and iframes:
                for i, iframe in enumerate(iframes):
                    try:
                        print(f"尝试进入iframe {i}")
                        self.driver.switch_to.frame(iframe)
                        time.sleep(3)
                        
                        if self.try_extract_from_current_page():
                            found_data = True
                            break
                        
                        # 切换回主页面
                        self.driver.switch_to.default_content()
                        
                    except Exception as e:
                        print(f"处理iframe {i} 出错: {e}")
                        self.driver.switch_to.default_content()
                        continue
            
            if not found_data:
                print("未找到说说内容，开始调试...")
                self.debug_page_structure()
                    
        except Exception as e:
            print(f"提取数据出错: {e}")
            
        # 确保切换回主页面
        try:
            self.driver.switch_to.default_content()
        except:
            pass
        
        print(f"共提取到 {len(self.data)} 条说说")
    
    def try_extract_from_current_page(self):
        """尝试从当前页面提取数据"""
        print(f"当前页面URL: {self.driver.current_url}")
        print(f"当前页面标题: {self.driver.title}")
        
        # 等待页面加载
        time.sleep(5)
        
        # 如果在主页面，先检查是否需要等待iframe加载
        if "user.qzone.qq.com" in self.driver.current_url and "/311" in self.driver.current_url:
            print("检测到说说页面，等待应用iframe加载...")
            try:
                # 等待iframe出现
                iframe = self.wait.until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "#app_container iframe, .app_canvas_frame"))
                )
                print("找到应用iframe，切换到iframe中...")
                self.driver.switch_to.frame(iframe)
                time.sleep(5)
                
                # 在iframe中查找说说内容
                return self.extract_from_iframe()
                
            except Exception as e:
                print(f"无法找到或切换到iframe: {e}")
                self.driver.switch_to.default_content()
        
        # 尝试多种可能的选择器
        selectors = [
            ".f-single",
            ".msgcnt", 
            ".mod-topic",
            ".feed-item",
            "[data-type='1']",
            ".my-msg",
            ".msg-item",
            ".item",
            ".feed",
            "li[id*='feed']",
            "div[id*='feed']",
            "li[class*='feed']",
            "div[class*='feed']"
        ]
        
        for selector in selectors:
            try:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements and len(elements) > 0:
                    print(f"找到 {len(elements)} 个元素，使用选择器: {selector}")
                    self.extract_with_selector(selector)
                    return len(self.data) > 0
            except Exception as e:
                continue
        
        return False
    
    def extract_from_iframe(self):
        """从iframe中提取说说数据"""
        print("在iframe中查找说说内容...")
        
        # 等待iframe内容加载
        time.sleep(10)  # 增加等待时间
        
        # 先分析iframe的HTML结构
        self.analyze_iframe_structure()
        
        # 基于分析结果，使用正确的选择器
        potential_selectors = [
            # 根据iframe结构分析的结果，优先使用这些选择器
            "#msgList li.feed",           # 最精确的选择器
            "ol.mod_feed_lst li.feed",    # 备选1
            "li.feed",                    # 备选2
            "#msgList li",                # 备选3
            "ol#msgList li",              # 备选4
        ]
        
        best_selector = None
        best_count = 0
        
        # 找到包含最多元素且有文本内容的选择器
        for selector in potential_selectors:
            try:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    # 检查元素是否包含文本内容
                    text_elements = [elem for elem in elements if elem.text.strip()]
                    if len(text_elements) > best_count and len(text_elements) >= 1:
                        best_count = len(text_elements)
                        best_selector = selector
                        print(f"候选选择器 {selector}: {len(text_elements)} 个有内容的元素")
                        
                        # 显示第一个元素的内容样例
                        if text_elements:
                            sample_text = text_elements[0].text.strip()[:100]
                            print(f"  样例内容: {sample_text}")
                            
            except Exception as e:
                continue
        
        if best_selector:
            print(f"\n使用最佳选择器: {best_selector} (找到 {best_count} 个元素)")
            return self.extract_with_best_selector(best_selector)
        else:
            print("未找到合适的选择器")
            return False
    
    def analyze_iframe_structure(self):
        """分析iframe的HTML结构"""
        try:
            print("\n=== iframe结构分析 ===")
            print(f"iframe URL: {self.driver.current_url}")
            print(f"iframe 标题: {self.driver.title}")
            
            # 查找所有可能包含说说的元素
            common_tags = ["ul", "ol", "div", "li", "article", "section"]
            for tag in common_tags:
                elements = self.driver.find_elements(By.TAG_NAME, tag)
                if elements:
                    # 只显示有内容的元素
                    content_elements = [elem for elem in elements if elem.text.strip() and len(elem.text.strip()) > 20]
                    if content_elements:
                        print(f"{tag}: {len(content_elements)} 个有内容的元素")
                        
                        # 显示前3个元素的class和id属性
                        for i, elem in enumerate(content_elements[:3]):
                            class_attr = elem.get_attribute("class") or ""
                            id_attr = elem.get_attribute("id") or ""
                            text_sample = elem.text.strip()[:50].replace('\n', ' ')
                            print(f"  {i+1}. class='{class_attr}' id='{id_attr}' 内容='{text_sample}'")
            
            # 检查是否有分页元素
            pagination_selectors = [".page", ".pager", ".pagination", "[class*='page']", "[class*='next']"]
            for selector in pagination_selectors:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    print(f"找到分页元素: {selector} ({len(elements)}个)")
            
            print("=== 分析完成 ===\n")
            
        except Exception as e:
            print(f"分析iframe结构出错: {e}")
    
    def extract_with_best_selector(self, selector):
        """使用最佳选择器提取数据 - 支持多页提取"""
        try:
            page_num = 1
            total_extracted = 0
            max_pages = 50  # 最大页数限制，防止无限循环
            
            while page_num <= max_pages:
                print(f"\n--- 第 {page_num} 页 ---")
                
                # 获取当前页面的说说元素
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                print(f"当前页面找到 {len(elements)} 个元素")
                
                if not elements:
                    print("没有找到更多说说元素，结束提取")
                    break
                
                current_count = len(self.data)
                page_processed = 0
                
                # 处理当前页面的说说
                for i, item in enumerate(elements):
                    try:
                        # 检查是否已经处理过这个说说（避免重复）
                        item_text = item.text.strip()
                        if len(item_text) < 10:
                            continue
                        
                        # 检查是否重复（简单的重复检测）
                        is_duplicate = False
                        for existing_data in self.data:
                            if existing_data.get('raw_text', '') == item_text:
                                is_duplicate = True
                                break
                        
                        if is_duplicate:
                            continue
                        
                        # 提取说说数据
                        shuoshuo_data = self.parse_shuoshuo_item_advanced(item)
                        if shuoshuo_data:
                            self.data.append(shuoshuo_data)
                            page_processed += 1
                            total_extracted += 1
                            print(f"  [{total_extracted}] {shuoshuo_data['content'][:40]}...")
                        
                    except Exception as e:
                        print(f"  处理第 {i+1} 个元素出错: {e}")
                        continue
                
                page_new_count = len(self.data) - current_count
                print(f"第 {page_num} 页提取了 {page_new_count} 条新说说")
                
                # 如果当前页没有新内容，可能已经到最后一页
                if page_new_count == 0:
                    print("当前页没有新内容，可能已到最后一页")
                    
                    # 再尝试一次翻页，可能页面还在加载
                    if self.try_load_more_content():
                        print("翻页成功，继续下一轮提取")
                        page_num += 1
                        continue
                    else:
                        print("无法翻页，结束提取")
                        break
                
                # 每页都保存一次数据（避免数据丢失）
                if total_extracted > 0 and total_extracted % 50 == 0:  # 每50条保存一次
                    print(f"已提取{total_extracted}条，进行中间保存...")
                    self.save_intermediate_data()
                
                # 尝试翻到下一页
                print(f"尝试从第 {page_num} 页翻到第 {page_num + 1} 页...")
                if self.try_load_more_content():
                    print("✓ 翻页成功")
                    page_num += 1
                    time.sleep(2)  # 等待新页面加载
                else:
                    print("✗ 翻页失败，可能已到最后一页")
                    break
            
            print(f"\n=== 提取完成 ===")
            print(f"总共提取了 {total_extracted} 条说说，遍历了 {page_num} 页")
            
            return total_extracted > 0
            
        except Exception as e:
            print(f"使用选择器 {selector} 提取数据出错: {e}")
            return False
    
    def parse_shuoshuo_item_advanced(self, item):
        """高级说说项目解析 - 针对QQ空间说说格式优化"""
        try:
            import re
            
            # 获取完整文本内容
            full_text = item.text.strip()
            
            if not full_text:
                return None
            
            print(f"  正在解析: {full_text[:50]}...")
            
            # QQ空间说说的典型格式：
            # "用户名 说说内容 时间 互动信息"
            # 需要提取用户名、内容和时间
            
            # 分离用户名（通常在开头）
            username_match = re.match(r'^([^\s]+)\s+', full_text)
            username = username_match.group(1) if username_match else ""
            
            # 移除用户名后的内容
            content_text = full_text
            if username:
                content_text = full_text[len(username):].strip()
            
            # 查找时间信息（更全面的时间模式）
            time_patterns = [
                r'(\d{4}-\d{1,2}-\d{1,2}\s+\d{1,2}:\d{2})',  # 2024-1-1 12:34
                r'(\d{1,2}月\d{1,2}日\s+\d{1,2}:\d{2})',     # 1月1日 12:34
                r'(\d{1,2}月\d{1,2}日)',                      # 1月1日
                r'(\d{4}-\d{1,2}-\d{1,2})',                  # 2024-1-1
                r'(\d{1,2}:\d{2})',                          # 12:34
                r'(昨天\s+\d{1,2}:\d{2})',                   # 昨天 12:34
                r'(今天\s+\d{1,2}:\d{2})',                   # 今天 12:34
                r'(前天\s+\d{1,2}:\d{2})',                   # 前天 12:34
                r'(\d+分钟前)',                              # 30分钟前
                r'(\d+小时前)',                              # 2小时前
                r'(昨天|今天|前天)',                          # 相对时间
            ]
            
            time_str = ""
            content = content_text
            
            # 查找时间并从内容中移除
            for pattern in time_patterns:
                match = re.search(pattern, content_text)
                if match:
                    time_str = match.group(1)
                    # 从内容中移除时间部分
                    content = re.sub(pattern, '', content_text).strip()
                    break
            
            # 移除常见的互动信息（点赞、评论等）
            interaction_patterns = [
                r'赞\s*\[\d+\]',                    # 赞 [数字]
                r'\d+个人觉得很赞',                 # X个人觉得很赞
                r'评论\s*\[\d+\]',                  # 评论 [数字]
                r'\d+条评论',                       # X条评论
                r'转发\s*\[\d+\]',                  # 转发 [数字]
                r'来自.*客户端',                    # 来自XX客户端
                r'回复$',                          # 末尾的回复
                r'^\s*:\s*',                      # 开头的冒号
            ]
            
            for pattern in interaction_patterns:
                content = re.sub(pattern, '', content)
            
            # 尝试查找图片
            images = []
            try:
                img_elements = item.find_elements(By.TAG_NAME, "img")
                for img in img_elements:
                    src = img.get_attribute("src")
                    # 过滤掉头像和表情等小图片，只保留说说图片
                    if src and any(keyword in src.lower() for keyword in ["qpic", "photo", "image", "pic"]):
                        # 排除明显的头像图片
                        if not any(exclude in src.lower() for exclude in ["head", "avatar", "face"]):
                            images.append(src)
            except Exception as e:
                print(f"    提取图片出错: {e}")
            
            # 清理内容
            content = re.sub(r'\s+', ' ', content).strip()
            content = content.strip('：:')  # 移除开头结尾的冒号
            
            # 验证是否为有效的说说内容
            if len(content) >= 3 or images:  # 降低最小长度要求
                result = {
                    "username": username,
                    "content": content,
                    "time": time_str,
                    "images": images,
                    "raw_text": full_text,
                    "extracted_at": datetime.now().isoformat()
                }
                print(f"    ✓ 成功提取: 用户={username}, 内容={content[:30]}..., 时间={time_str}")
                return result
            else:
                print(f"    ✗ 内容太短，跳过: {content}")
                
        except Exception as e:
            print(f"    解析说说项目出错: {e}")
            
        return None
    
    def try_load_more_content(self):
        """尝试加载更多内容 - 人机协作版"""
        print("\n=== 开始尝试翻页 ===")
        
        # 先分析分页结构
        self.analyze_pagination_structure()
        
        page_loaded = False
        
        # 方法1: 查找分页按钮并点击
        page_loaded = self.try_click_pagination_buttons()
        
        if not page_loaded:
            # 方法2: 尝试滚动加载
            page_loaded = self.try_scroll_loading()
        
        if not page_loaded:
            # 方法3: 尝试JavaScript触发分页
            page_loaded = self.try_javascript_pagination()
        
        # 方法4: 人工协助翻页
        if not page_loaded:
            page_loaded = self.manual_pagination_assistance()
        
        print(f"翻页结果: {'成功' if page_loaded else '失败'}")
        return page_loaded
    
    def manual_pagination_assistance(self):
        """人工协助翻页"""
        print("\n=== 需要人工协助翻页 ===")
        print("自动翻页失败，需要您的协助！")
        print("请在浏览器中手动操作：")
        print("1. 点击'下一页'按钮")
        print("2. 或者滚动到底部触发加载更多")
        print("3. 或者点击数字页码")
        print("4. 等待新内容加载完成")
        print()
        
        # 记录翻页前的说说数量
        before_count = len(self.driver.find_elements(By.CSS_SELECTOR, "#msgList li.feed"))
        print(f"翻页前说说数量: {before_count}")
        
        while True:
            user_choice = input("选择操作：\n[1] 我已经手动翻页，继续提取\n[2] 跳过翻页，结束提取\n[3] 等待30秒让我操作\n[4] 检查当前页面状态\n请输入选择 (1-4): ").strip()
            
            if user_choice == '1':
                # 检查是否真的有新内容
                after_count = len(self.driver.find_elements(By.CSS_SELECTOR, "#msgList li.feed"))
                print(f"翻页后说说数量: {after_count}")
                
                if after_count > before_count:
                    print("✓ 检测到新内容，继续提取")
                    return True
                else:
                    print("⚠ 未检测到新内容")
                    retry = input("是否重新检查？(y/n): ").strip().lower()
                    if retry == 'y':
                        continue
                    else:
                        return False
            
            elif user_choice == '2':
                print("用户选择结束提取")
                return False
            
            elif user_choice == '3':
                print("等待30秒，请进行手动操作...")
                for i in range(30, 0, -1):
                    print(f"\r剩余时间: {i} 秒", end='', flush=True)
                    time.sleep(1)
                print("\n等待结束")
                
                # 检查是否有变化
                after_count = len(self.driver.find_elements(By.CSS_SELECTOR, "#msgList li.feed"))
                if after_count > before_count:
                    print(f"✓ 检测到新内容 ({before_count} -> {after_count})")
                    return True
                else:
                    print(f"暂未检测到新内容 ({before_count} -> {after_count})")
                    continue
            
            elif user_choice == '4':
                # 显示当前页面状态
                self.show_current_page_status()
                continue
            
            else:
                print("无效选择，请重新输入")
                continue
    
    def show_current_page_status(self):
        """显示当前页面状态"""
        try:
            print("\n=== 当前页面状态 ===")
            current_url = self.driver.current_url
            current_title = self.driver.title
            feed_count = len(self.driver.find_elements(By.CSS_SELECTOR, "#msgList li.feed"))
            
            print(f"页面URL: {current_url}")
            print(f"页面标题: {current_title}")
            print(f"当前说说数量: {feed_count}")
            print(f"已提取说说数量: {len(self.data)}")
            
            # 查找分页相关元素
            pagination_elements = self.driver.find_elements(By.CSS_SELECTOR, "[class*='page'], [class*='next'], [class*='prev']")
            if pagination_elements:
                print(f"找到 {len(pagination_elements)} 个分页相关元素")
                for i, elem in enumerate(pagination_elements[:5]):  # 只显示前5个
                    try:
                        text = elem.text.strip()
                        is_displayed = elem.is_displayed()
                        is_enabled = elem.is_enabled()
                        print(f"  {i+1}. 文本='{text}' 可见={is_displayed} 可点击={is_enabled}")
                    except:
                        pass
            else:
                print("未找到分页元素")
            
            print("==================")
            
        except Exception as e:
            print(f"获取页面状态出错: {e}")
    
    def save_intermediate_data(self):
        """中间保存数据"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            temp_json_filename = f"qq_shuoshuo_temp_{timestamp}.json"
            
            with open(temp_json_filename, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            
            print(f"中间数据已保存到 {temp_json_filename}")
            
        except Exception as e:
            print(f"中间保存出错: {e}")
    
    def analyze_pagination_structure(self):
        """分析分页结构"""
        print("分析分页结构...")
        
        try:
            # 查找所有可能的分页相关元素
            pagination_selectors = [
                "[class*='page']", "[class*='next']", "[class*='prev']",
                "[id*='page']", "[id*='next']", "[id*='prev']",
                "a[href*='page']", "a[onclick*='page']"
            ]
            
            for selector in pagination_selectors:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    print(f"  {selector}: {len(elements)} 个元素")
                    
                    # 显示前3个元素的详细信息
                    for i, elem in enumerate(elements[:3]):
                        try:
                            tag_name = elem.tag_name
                            text = elem.text.strip()
                            class_attr = elem.get_attribute("class") or ""
                            id_attr = elem.get_attribute("id") or ""
                            href = elem.get_attribute("href") or ""
                            onclick = elem.get_attribute("onclick") or ""
                            is_displayed = elem.is_displayed()
                            is_enabled = elem.is_enabled()
                            
                            print(f"    [{i+1}] <{tag_name}> 文本='{text}' class='{class_attr}' id='{id_attr}'")
                            print(f"        href='{href}' onclick='{onclick}'")
                            print(f"        显示={is_displayed} 可点击={is_enabled}")
                            
                        except Exception as e:
                            print(f"    [{i+1}] 分析元素出错: {e}")
                            
        except Exception as e:
            print(f"分析分页结构出错: {e}")
    
    def try_click_pagination_buttons(self):
        """尝试点击分页按钮"""
        print("尝试点击分页按钮...")
        
        # 优先级从高到低的选择器列表
        next_selectors = [
            # 最可能的下一页按钮
            "a:contains('下一页')",
            "a[title='下一页']",
            "a[title*='下一页']",
            ".next:not(.disabled):not([disabled])",
            "a.next:not(.disabled)",
            
            # 通用的next选择器
            "[class*='next']:not(.disabled):not([disabled])",
            "a[class*='next']:not(.disabled)",
            "button[class*='next']:not(.disabled)",
            
            # 分页容器中的下一页
            "[class*='page'] a:contains('下一页')",
            "[class*='page'] .next",
            "[id*='page'] .next",
            
            # 数字分页（查找当前页之后的数字）
            ".page_nav a",
            ".pager a",
        ]
        
        for selector in next_selectors:
            try:
                # 特殊处理包含文本的选择器
                if ":contains(" in selector:
                    # Selenium不支持:contains，需要用XPath
                    text_to_find = selector.split(":contains('")[1].split("')")[0]
                    xpath = f"//a[contains(text(), '{text_to_find}')]"
                    elements = self.driver.find_elements(By.XPATH, xpath)
                else:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                
                for element in elements:
                    try:
                        if element.is_displayed() and element.is_enabled():
                            # 检查元素是否被禁用
                            disabled = element.get_attribute("disabled")
                            class_list = element.get_attribute("class") or ""
                            
                            if disabled or "disabled" in class_list.lower():
                                continue
                            
                            print(f"  找到可点击的分页按钮: {selector}")
                            print(f"    元素文本: '{element.text}'")
                            print(f"    元素class: '{class_list}'")
                            
                            # 滚动到元素可见位置
                            self.driver.execute_script("arguments[0].scrollIntoView();", element)
                            time.sleep(1)
                            
                            # 尝试多种点击方式
                            success = False
                            
                            # 方法1: 普通点击
                            try:
                                element.click()
                                success = True
                                print("  ✓ 普通点击成功")
                            except Exception as e:
                                print(f"  普通点击失败: {e}")
                            
                            # 方法2: JavaScript点击
                            if not success:
                                try:
                                    self.driver.execute_script("arguments[0].click();", element)
                                    success = True
                                    print("  ✓ JavaScript点击成功")
                                except Exception as e:
                                    print(f"  JavaScript点击失败: {e}")
                            
                            # 方法3: 模拟鼠标点击
                            if not success:
                                try:
                                    from selenium.webdriver.common.action_chains import ActionChains
                                    actions = ActionChains(self.driver)
                                    actions.move_to_element(element).click().perform()
                                    success = True
                                    print("  ✓ ActionChains点击成功")
                                except Exception as e:
                                    print(f"  ActionChains点击失败: {e}")
                            
                            if success:
                                print("  等待页面加载...")
                                time.sleep(5)  # 等待新页面加载
                                return True
                            
                    except Exception as e:
                        print(f"    点击元素出错: {e}")
                        continue
                        
            except Exception as e:
                print(f"  选择器 {selector} 出错: {e}")
                continue
        
        print("  未找到可点击的分页按钮")
        return False
    
    def try_scroll_loading(self):
        """尝试滚动加载"""
        print("尝试滚动加载...")
        
        try:
            # 记录当前说说数量
            current_feeds = len(self.driver.find_elements(By.CSS_SELECTOR, "#msgList li.feed"))
            print(f"  当前说说数量: {current_feeds}")
            
            # 滚动到页面底部
            last_height = self.driver.execute_script("return document.body.scrollHeight")
            print(f"  当前页面高度: {last_height}")
            
            for i in range(5):  # 尝试滚动5次
                # 滚动到底部
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(3)
                
                # 检查是否有新内容加载
                new_height = self.driver.execute_script("return document.body.scrollHeight")
                new_feeds = len(self.driver.find_elements(By.CSS_SELECTOR, "#msgList li.feed"))
                
                print(f"  第{i+1}次滚动: 高度 {last_height} -> {new_height}, 说说数量 {current_feeds} -> {new_feeds}")
                
                if new_feeds > current_feeds:
                    print("  ✓ 检测到新内容加载")
                    return True
                
                if new_height == last_height:
                    print("  页面高度未变化，可能已到底部")
                    break
                    
                last_height = new_height
                current_feeds = new_feeds
                
        except Exception as e:
            print(f"  滚动加载出错: {e}")
        
        return False
    
    def try_javascript_pagination(self):
        """尝试JavaScript触发分页"""
        print("尝试JavaScript触发分页...")
        
        try:
            # 查找包含分页逻辑的JavaScript函数
            js_commands = [
                "if(typeof nextPage === 'function') { nextPage(); }",
                "if(typeof loadMore === 'function') { loadMore(); }",
                "if(typeof loadNext === 'function') { loadNext(); }",
                # QQ空间可能的分页函数
                "if(typeof g_PagingMgr !== 'undefined' && g_PagingMgr.loadNext) { g_PagingMgr.loadNext(); }",
                "if(typeof pageNext === 'function') { pageNext(); }",
            ]
            
            for js_cmd in js_commands:
                try:
                    print(f"  执行JavaScript: {js_cmd}")
                    self.driver.execute_script(js_cmd)
                    time.sleep(3)
                    
                    # 检查是否有新内容
                    current_feeds = len(self.driver.find_elements(By.CSS_SELECTOR, "#msgList li.feed"))
                    if current_feeds > len(self.data):
                        print("  ✓ JavaScript触发成功")
                        return True
                        
                except Exception as e:
                    print(f"    执行失败: {e}")
                    continue
                    
        except Exception as e:
            print(f"  JavaScript分页出错: {e}")
        
        return False
    
    def try_next_page_in_iframe(self):
        """在iframe中尝试翻页"""
        try:
            # 常见的翻页按钮选择器
            next_selectors = [
                ".pager .next",
                ".page .next", 
                "a[title*='下一页']",
                "a[class*='next']",
                ".next",
                "[data-role='next']"
            ]
            
            for selector in next_selectors:
                try:
                    next_button = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if next_button and "disabled" not in next_button[0].get_attribute("class"):
                        print(f"找到下一页按钮: {selector}")
                        next_button[0].click()
                        time.sleep(3)
                        return True
                except Exception as e:
                    continue
            
            # 尝试滚动加载更多
            print("尝试滚动加载更多内容...")
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(3)
            
        except Exception as e:
            print(f"翻页出错: {e}")
        
        return False
    
    def debug_page_structure(self):
        """调试页面结构"""
        print("\n--- 调试信息 ---")
        print(f"当前URL: {self.driver.current_url}")
        print(f"页面标题: {self.driver.title}")
        
        # 检查是否在iframe中
        iframes = self.driver.find_elements(By.TAG_NAME, "iframe")
        if iframes:
            print(f"发现 {len(iframes)} 个iframe")
            for i, iframe in enumerate(iframes):
                try:
                    src = iframe.get_attribute("src")
                    print(f"Iframe {i}: {src}")
                except:
                    pass
        
        # 查找可能包含说说的元素
        possible_containers = [
            "div[class*='msg']",
            "div[class*='feed']", 
            "div[class*='topic']",
            "div[class*='content']",
            "li[class*='item']"
        ]
        
        for selector in possible_containers:
            try:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    print(f"找到 {len(elements)} 个可能的容器: {selector}")
            except:
                pass
    
    def extract_with_selector(self, selector):
        """使用指定选择器提取数据"""
        page_num = 1
        while True:
            print(f"正在提取第{page_num}页...")
            
            try:
                shuoshuo_list = self.wait.until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, selector))
                )
                
                if not shuoshuo_list:
                    print("没有找到更多说说")
                    break
                
                current_count = len(self.data)
                for item in shuoshuo_list:
                    try:
                        shuoshuo_data = self.parse_shuoshuo_item(item)
                        if shuoshuo_data:
                            self.data.append(shuoshuo_data)
                    except Exception as e:
                        print(f"解析说说项目出错: {e}")
                        continue
                
                new_count = len(self.data) - current_count
                print(f"本页提取到 {new_count} 条说说")
                
                # 尝试找到下一页按钮
                next_selectors = [
                    ".page .next",
                    ".next",
                    "[data-role='next']",
                    ".pager .next"
                ]
                
                next_clicked = False
                for next_sel in next_selectors:
                    try:
                        next_button = self.driver.find_elements(By.CSS_SELECTOR, next_sel)
                        if next_button and "disabled" not in next_button[0].get_attribute("class"):
                            next_button[0].click()
                            time.sleep(3)
                            next_clicked = True
                            break
                    except:
                        continue
                
                if not next_clicked:
                    print("没有找到下一页按钮或已到最后一页")
                    break
                    
                page_num += 1
                
                # 防止无限循环
                if page_num > 50:
                    print("已提取50页，停止提取")
                    break
                    
            except TimeoutException:
                print("页面加载超时，尝试继续...")
                break
        
    def parse_shuoshuo_item(self, item):
        """解析单个说说项目"""
        try:
            content = ""
            time_str = ""
            images = []
            
            # 尝试多种内容选择器
            content_selectors = [
                ".txt-box .f-info",
                ".f-info",
                ".msgcnt",
                ".content",
                ".text",
                ".feed-content",
                "[data-role='content']"
            ]
            
            for selector in content_selectors:
                try:
                    content_elem = item.find_element(By.CSS_SELECTOR, selector)
                    content = content_elem.text.strip()
                    if content:
                        break
                except NoSuchElementException:
                    continue
            
            # 尝试多种时间选择器
            time_selectors = [
                ".info .c-tx3",
                ".c-tx3",
                ".time",
                ".date",
                ".publish-time",
                "[data-role='time']"
            ]
            
            for selector in time_selectors:
                try:
                    time_elem = item.find_element(By.CSS_SELECTOR, selector)
                    time_str = time_elem.text.strip()
                    if time_str:
                        break
                except NoSuchElementException:
                    continue
            
            # 尝试多种图片选择器
            image_selectors = [
                ".img-box img",
                ".photos img",
                ".pic img",
                "img[data-role='photo']",
                ".feed-image img"
            ]
            
            for selector in image_selectors:
                try:
                    img_elems = item.find_elements(By.CSS_SELECTOR, selector)
                    images = [img.get_attribute("src") for img in img_elems if img.get_attribute("src")]
                    if images:
                        break
                except NoSuchElementException:
                    continue
            
            # 如果没有找到内容，尝试获取整个item的文本
            if not content:
                content = item.text.strip()[:200]  # 限制长度避免过长
            
            if content or images:
                return {
                    "content": content,
                    "time": time_str,
                    "images": images,
                    "extracted_at": datetime.now().isoformat()
                }
                
        except Exception as e:
            print(f"解析说说项目出错: {e}")
            
        return None
    
    def save_to_json(self, filename="qq_shuoshuo.json"):
        """保存为JSON格式"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            print(f"数据已保存到 {filename}")
        except Exception as e:
            print(f"保存JSON文件出错: {e}")
    
    def save_to_csv(self, filename="qq_shuoshuo.csv"):
        """保存为CSV格式"""
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                if not self.data:
                    return
                    
                writer = csv.DictWriter(f, fieldnames=self.data[0].keys())
                writer.writeheader()
                
                for row in self.data:
                    row_copy = row.copy()
                    row_copy['images'] = '; '.join(row_copy['images']) if row_copy['images'] else ''
                    writer.writerow(row_copy)
                    
            print(f"数据已保存到 {filename}")
        except Exception as e:
            print(f"保存CSV文件出错: {e}")
    
    def cleanup(self):
        """清理资源"""
        if self.driver:
            self.driver.quit()
    
    def run(self):
        """主运行方法"""
        try:
            print("QQ空间说说导出工具启动")
            
            self.setup_driver()
            
            if self.login_qq():
                self.extract_shuoshuo_data()
                
                if self.data:
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    json_filename = f"qq_shuoshuo_{timestamp}.json"
                    csv_filename = f"qq_shuoshuo_{timestamp}.csv"
                    
                    self.save_to_json(json_filename)
                    self.save_to_csv(csv_filename)
                    
                    print(f"\n导出完成！")
                    print(f"JSON文件: {json_filename}")
                    print(f"CSV文件: {csv_filename}")
                else:
                    print("没有提取到任何数据")
            
        except KeyboardInterrupt:
            print("\n用户中断操作")
        except Exception as e:
            print(f"运行出错: {e}")
        finally:
            self.cleanup()


if __name__ == "__main__":
    exporter = QQSpaceExporter()
    exporter.run()