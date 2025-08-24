#!/usr/bin/env python3
"""
QQ空间说说导出工具 - 断点续传版本
可以从指定页码开始提取，支持合并之前的数据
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


class QQSpaceResumeExporter:
    def __init__(self, start_page=1, existing_data_file=None):
        self.driver = None
        self.wait = None
        self.data = []
        self.start_page = start_page
        self.existing_data_file = existing_data_file
        
        # 加载已有数据
        if existing_data_file and os.path.exists(existing_data_file):
            self.load_existing_data()
            
    def load_existing_data(self):
        """加载已有的数据"""
        try:
            with open(self.existing_data_file, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
            print(f"✓ 已加载 {len(self.data)} 条已有数据")
        except Exception as e:
            print(f"加载已有数据失败: {e}")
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
            from selenium.webdriver.chrome.service import Service
            from webdriver_manager.chrome import ChromeDriverManager
            
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
        except ImportError:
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
    
    def navigate_to_page(self, page_number):
        """导航到指定页码"""
        print(f"正在导航到第 {page_number} 页...")
        
        try:
            # 先访问说说页面
            base_url = self.driver.current_url.rstrip('/')
            shuoshuo_url = f"{base_url}/311"
            self.driver.get(shuoshuo_url)
            time.sleep(5)
            
            # 等待iframe加载并切换
            iframe = self.wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "#app_container iframe, .app_canvas_frame"))
            )
            self.driver.switch_to.frame(iframe)
            time.sleep(3)
            
            if page_number == 1:
                print("已在第1页")
                return True
            
            # 尝试多种方式跳转到指定页码
            success = False
            
            # 方法1: 查找"到页"输入框
            try:
                page_input = self.driver.find_element(By.CSS_SELECTOR, "input[id*='page'], input[class*='page']")
                if page_input:
                    page_input.clear()
                    page_input.send_keys(str(page_number))
                    
                    # 查找确定按钮
                    submit_buttons = self.driver.find_elements(By.XPATH, "//a[contains(text(), '确定')] | //button[contains(text(), '确定')] | //input[@value='确定']")
                    if submit_buttons:
                        submit_buttons[0].click()
                        time.sleep(5)
                        success = True
                        print(f"✓ 通过输入框跳转到第 {page_number} 页")
            except Exception as e:
                print(f"输入框跳转失败: {e}")
            
            # 方法2: 直接点击页码链接
            if not success:
                try:
                    page_links = self.driver.find_elements(By.XPATH, f"//a[text()='{page_number}']")
                    if page_links:
                        page_links[0].click()
                        time.sleep(5)
                        success = True
                        print(f"✓ 通过点击页码跳转到第 {page_number} 页")
                except Exception as e:
                    print(f"点击页码失败: {e}")
            
            # 方法3: 使用JavaScript直接跳转
            if not success:
                try:
                    js_commands = [
                        f"if(typeof jumpToPage === 'function') {{ jumpToPage({page_number}); }}",
                        f"if(typeof gotoPage === 'function') {{ gotoPage({page_number}); }}",
                        f"if(window.pager && window.pager.gotoPage) {{ window.pager.gotoPage({page_number}); }}",
                    ]
                    
                    for js_cmd in js_commands:
                        try:
                            self.driver.execute_script(js_cmd)
                            time.sleep(3)
                            
                            # 检查是否成功
                            current_elements = self.driver.find_elements(By.CSS_SELECTOR, "#msgList li.feed")
                            if current_elements:
                                success = True
                                print(f"✓ 通过JavaScript跳转到第 {page_number} 页")
                                break
                        except:
                            continue
                except Exception as e:
                    print(f"JavaScript跳转失败: {e}")
            
            if not success:
                print(f"⚠ 自动跳转到第 {page_number} 页失败，请手动操作")
                print("请在浏览器中手动跳转到目标页码，然后按Enter继续...")
                input("手动跳转完成后按Enter键继续...")
            
            return True
            
        except Exception as e:
            print(f"导航到页面出错: {e}")
            return False
    
    def extract_from_current_position(self, max_pages=100):
        """从当前位置开始提取数据"""
        try:
            page_num = self.start_page
            total_extracted = 0
            max_total_pages = self.start_page + max_pages - 1
            
            print(f"从第 {self.start_page} 页开始提取，最多提取到第 {max_total_pages} 页")
            
            while page_num <= max_total_pages:
                print(f"\n--- 第 {page_num} 页 ---")
                
                # 获取当前页面的说说元素
                elements = self.driver.find_elements(By.CSS_SELECTOR, "#msgList li.feed")
                print(f"当前页面找到 {len(elements)} 个说说元素")
                
                if not elements:
                    print("没有找到说说元素，可能已到最后")
                    break
                
                current_count = len(self.data)
                
                # 处理当前页面的说说
                for i, item in enumerate(elements):
                    try:
                        item_text = item.text.strip()
                        if len(item_text) < 10:
                            continue
                        
                        # 检查是否重复
                        is_duplicate = any(existing.get('raw_text', '') == item_text for existing in self.data)
                        if is_duplicate:
                            continue
                        
                        # 提取说说数据
                        shuoshuo_data = self.parse_shuoshuo_item(item)
                        if shuoshuo_data:
                            self.data.append(shuoshuo_data)
                            total_extracted += 1
                            print(f"  [{total_extracted}] {shuoshuo_data['content'][:40]}...")
                        
                    except Exception as e:
                        continue
                
                page_new_count = len(self.data) - current_count
                print(f"第 {page_num} 页提取了 {page_new_count} 条新说说")
                
                # 中间保存
                if total_extracted > 0 and total_extracted % 50 == 0:
                    self.save_intermediate_data()
                
                # 尝试翻到下一页
                if page_num < max_total_pages:
                    if self.try_go_next_page():
                        page_num += 1
                        time.sleep(3)
                    else:
                        print("无法翻到下一页，询问用户操作...")
                        if self.manual_pagination_assistance():
                            page_num += 1
                            time.sleep(3)
                        else:
                            break
                else:
                    break
            
            print(f"\n=== 提取完成 ===")
            print(f"从第 {self.start_page} 页开始，总共提取了 {total_extracted} 条新说说")
            print(f"当前总数据量: {len(self.data)} 条说说")
            
            return True
            
        except Exception as e:
            print(f"提取数据出错: {e}")
            return False
    
    def parse_shuoshuo_item(self, item):
        """解析说说项目"""
        try:
            import re
            
            full_text = item.text.strip()
            if not full_text:
                return None
            
            # 分离用户名
            username_match = re.match(r'^([^\s]+)\s+', full_text)
            username = username_match.group(1) if username_match else ""
            
            content_text = full_text[len(username):].strip() if username else full_text
            
            # 查找时间信息
            time_patterns = [
                r'(\d{4}-\d{1,2}-\d{1,2}\s+\d{1,2}:\d{2})',
                r'(\d{1,2}月\d{1,2}日\s+\d{1,2}:\d{2})',
                r'(\d{1,2}月\d{1,2}日)',
                r'(\d{1,2}:\d{2})',
                r'(\d+分钟前)',
                r'(\d+小时前)',
                r'(昨天|今天|前天)',
            ]
            
            time_str = ""
            content = content_text
            
            for pattern in time_patterns:
                match = re.search(pattern, content_text)
                if match:
                    time_str = match.group(1)
                    content = re.sub(pattern, '', content_text).strip()
                    break
            
            # 清理内容
            interaction_patterns = [
                r'赞\s*\[\d+\]', r'\d+个人觉得很赞', r'评论\s*\[\d+\]',
                r'\d+条评论', r'转发\s*\[\d+\]', r'来自.*客户端',
                r'回复$', r'^\s*:\s*',
            ]
            
            for pattern in interaction_patterns:
                content = re.sub(pattern, '', content)
            
            content = re.sub(r'\s+', ' ', content).strip().strip('：:')
            
            # 提取图片
            images = []
            try:
                img_elements = item.find_elements(By.TAG_NAME, "img")
                for img in img_elements:
                    src = img.get_attribute("src")
                    if src and any(keyword in src.lower() for keyword in ["qpic", "photo", "image", "pic"]):
                        if not any(exclude in src.lower() for exclude in ["head", "avatar", "face"]):
                            images.append(src)
            except:
                pass
            
            if len(content) >= 3 or images:
                return {
                    "username": username,
                    "content": content,
                    "time": time_str,
                    "images": images,
                    "raw_text": full_text,
                    "extracted_at": datetime.now().isoformat()
                }
                
        except Exception as e:
            pass
            
        return None
    
    def try_go_next_page(self):
        """尝试翻到下一页"""
        next_selectors = [
            "a[id*='next']",
            ".next:not(.disabled)",
            "a[title*='下一页']",
            "a:contains('下一页')"
        ]
        
        for selector in next_selectors:
            try:
                if ":contains(" in selector:
                    elements = self.driver.find_elements(By.XPATH, "//a[contains(text(), '下一页')]")
                else:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                
                for element in elements:
                    if element.is_displayed() and element.is_enabled():
                        try:
                            self.driver.execute_script("arguments[0].click();", element)
                            time.sleep(3)
                            return True
                        except:
                            continue
            except:
                continue
        
        return False
    
    def manual_pagination_assistance(self):
        """人工协助翻页"""
        print("\n=== 需要人工协助翻页 ===")
        print("请在浏览器中手动点击'下一页'或输入页码")
        
        before_count = len(self.driver.find_elements(By.CSS_SELECTOR, "#msgList li.feed"))
        
        while True:
            choice = input("选择：[1]已完成翻页 [2]结束提取 [3]等待30秒: ").strip()
            
            if choice == '1':
                after_count = len(self.driver.find_elements(By.CSS_SELECTOR, "#msgList li.feed"))
                if after_count >= before_count:  # 允许数量相等，可能是新页面内容相同
                    return True
                else:
                    print("未检测到页面变化，请重试")
                    continue
            elif choice == '2':
                return False
            elif choice == '3':
                print("等待30秒...")
                for i in range(30, 0, -1):
                    print(f"\r{i}", end='', flush=True)
                    time.sleep(1)
                print()
            else:
                print("无效选择")
    
    def save_intermediate_data(self):
        """保存中间数据"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"qq_shuoshuo_resume_temp_{timestamp}.json"
            
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            
            print(f"中间数据已保存: {filename}")
            
        except Exception as e:
            print(f"中间保存失败: {e}")
    
    def save_final_data(self):
        """保存最终数据"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            json_filename = f"qq_shuoshuo_resume_{timestamp}.json"
            csv_filename = f"qq_shuoshuo_resume_{timestamp}.csv"
            
            # 保存JSON
            with open(json_filename, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            print(f"JSON数据已保存: {json_filename}")
            
            # 保存CSV
            if self.data:
                with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=self.data[0].keys())
                    writer.writeheader()
                    
                    for row in self.data:
                        row_copy = row.copy()
                        row_copy['images'] = '; '.join(row_copy['images']) if row_copy['images'] else ''
                        writer.writerow(row_copy)
                        
                print(f"CSV数据已保存: {csv_filename}")
            
            return json_filename, csv_filename
            
        except Exception as e:
            print(f"保存最终数据失败: {e}")
            return None, None
    
    def cleanup(self):
        """清理资源"""
        try:
            self.driver.switch_to.default_content()
        except:
            pass
        
        if self.driver:
            self.driver.quit()
    
    def run(self, target_page=65, max_pages_per_run=20):
        """主运行方法"""
        try:
            print(f"QQ空间说说断点续传工具")
            print(f"起始页码: {self.start_page}")
            print(f"目标页码: {target_page}")
            print(f"已有数据: {len(self.data)} 条")
            
            self.setup_driver()
            
            if self.login_qq():
                if self.navigate_to_page(self.start_page):
                    max_pages = min(max_pages_per_run, target_page - self.start_page + 1)
                    self.extract_from_current_position(max_pages)
                    
                    json_file, csv_file = self.save_final_data()
                    
                    print(f"\n✓ 断点续传完成！")
                    print(f"总数据量: {len(self.data)} 条说说")
                    if json_file:
                        print(f"JSON文件: {json_file}")
                        print(f"CSV文件: {csv_file}")
            
        except KeyboardInterrupt:
            print("\n用户中断操作")
        except Exception as e:
            print(f"运行出错: {e}")
        finally:
            self.cleanup()


if __name__ == "__main__":
    print("QQ空间说说断点续传工具")
    
    # 获取用户输入
    start_page = input("请输入起始页码 (默认52): ").strip()
    start_page = int(start_page) if start_page.isdigit() else 52
    
    existing_file = input("请输入已有数据文件路径 (可选，直接按Enter跳过): ").strip()
    if not existing_file:
        existing_file = None
    
    target_page = input("请输入目标页码 (默认65): ").strip()
    target_page = int(target_page) if target_page.isdigit() else 65
    
    max_pages = input("本次最多提取多少页 (默认20): ").strip()
    max_pages = int(max_pages) if max_pages.isdigit() else 20
    
    print(f"\n配置信息:")
    print(f"起始页码: {start_page}")
    print(f"目标页码: {target_page}")
    print(f"本次最多提取: {max_pages} 页")
    print(f"已有数据文件: {existing_file or '无'}")
    
    confirm = input("\n确认开始? (y/n): ").strip().lower()
    if confirm == 'y':
        exporter = QQSpaceResumeExporter(start_page, existing_file)
        exporter.run(target_page, max_pages)
    else:
        print("已取消")