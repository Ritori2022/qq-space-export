#!/usr/bin/env python3
"""
QQ空间说说数据合并工具
用于合并多次导出的说说数据，去重并按时间排序
"""

import json
import csv
import os
from datetime import datetime
import glob


class QQDataMerger:
    def __init__(self):
        self.all_data = []
        self.duplicate_count = 0
    
    def load_json_files(self, file_patterns):
        """加载多个JSON文件"""
        files_loaded = []
        
        for pattern in file_patterns:
            files = glob.glob(pattern)
            for file_path in files:
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    print(f"✓ 加载文件: {file_path} ({len(data)} 条记录)")
                    
                    # 添加数据来源信息
                    for item in data:
                        if isinstance(item, dict):
                            item['source_file'] = os.path.basename(file_path)
                            self.all_data.append(item)
                    
                    files_loaded.append(file_path)
                    
                except Exception as e:
                    print(f"✗ 加载文件失败 {file_path}: {e}")
        
        print(f"\n总计加载 {len(files_loaded)} 个文件，{len(self.all_data)} 条记录")
        return files_loaded
    
    def remove_duplicates(self):
        """去除重复的说说"""
        print("\n开始去重...")
        
        seen_texts = set()
        unique_data = []
        
        for item in self.all_data:
            # 使用raw_text作为去重依据
            raw_text = item.get('raw_text', '')
            if not raw_text:
                # 如果没有raw_text，使用content + time组合
                raw_text = f"{item.get('content', '')}_{item.get('time', '')}"
            
            if raw_text not in seen_texts:
                seen_texts.add(raw_text)
                unique_data.append(item)
            else:
                self.duplicate_count += 1
        
        self.all_data = unique_data
        print(f"✓ 去重完成，移除 {self.duplicate_count} 条重复记录")
        print(f"✓ 保留 {len(self.all_data)} 条唯一记录")
    
    def sort_by_time(self):
        """按时间排序（尽力而为）"""
        print("\n开始排序...")
        
        def parse_time_for_sort(time_str):
            """解析时间字符串用于排序"""
            if not time_str:
                return datetime.min
            
            try:
                # 尝试各种时间格式
                time_formats = [
                    "%Y-%m-%d %H:%M",
                    "%m月%d日 %H:%M", 
                    "%H:%M",
                    "%Y-%m-%d"
                ]
                
                for fmt in time_formats:
                    try:
                        return datetime.strptime(time_str, fmt)
                    except:
                        continue
                
                # 处理相对时间
                if "分钟前" in time_str:
                    minutes = int(time_str.replace("分钟前", ""))
                    return datetime.now() - datetime.timedelta(minutes=minutes)
                elif "小时前" in time_str:
                    hours = int(time_str.replace("小时前", ""))
                    return datetime.now() - datetime.timedelta(hours=hours)
                elif "昨天" in time_str:
                    return datetime.now() - datetime.timedelta(days=1)
                elif "前天" in time_str:
                    return datetime.now() - datetime.timedelta(days=2)
                elif "今天" in time_str:
                    return datetime.now()
                
            except:
                pass
            
            return datetime.min
        
        # 按时间排序（降序，最新的在前）
        self.all_data.sort(key=lambda x: parse_time_for_sort(x.get('time', '')), reverse=True)
        print(f"✓ 按时间排序完成")
    
    def add_statistics(self):
        """添加统计信息"""
        print("\n生成统计信息...")
        
        # 按用户统计
        user_stats = {}
        time_stats = {}
        
        for item in self.all_data:
            username = item.get('username', '未知用户')
            user_stats[username] = user_stats.get(username, 0) + 1
            
            # 按年月统计
            time_str = item.get('time', '')
            if time_str:
                try:
                    if "月" in time_str and "日" in time_str:
                        month_key = time_str.split("日")[0] + "日"
                        time_stats[month_key] = time_stats.get(month_key, 0) + 1
                    elif ":" in time_str:
                        time_stats['今日'] = time_stats.get('今日', 0) + 1
                except:
                    pass
        
        print(f"✓ 用户统计: {len(user_stats)} 个用户")
        for user, count in sorted(user_stats.items(), key=lambda x: x[1], reverse=True)[:10]:
            print(f"  {user}: {count} 条")
        
        if time_stats:
            print(f"✓ 时间分布统计:")
            for time_period, count in sorted(time_stats.items(), key=lambda x: x[1], reverse=True)[:10]:
                print(f"  {time_period}: {count} 条")
        
        return user_stats, time_stats
    
    def save_merged_data(self, output_prefix="qq_shuoshuo_merged"):
        """保存合并后的数据"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_filename = f"{output_prefix}_{timestamp}.json"
        csv_filename = f"{output_prefix}_{timestamp}.csv"
        
        try:
            # 保存JSON
            with open(json_filename, 'w', encoding='utf-8') as f:
                json.dump(self.all_data, f, ensure_ascii=False, indent=2)
            print(f"\n✓ JSON文件已保存: {json_filename}")
            
            # 保存CSV
            if self.all_data:
                with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
                    # 获取所有可能的字段
                    all_keys = set()
                    for item in self.all_data:
                        all_keys.update(item.keys())
                    
                    writer = csv.DictWriter(f, fieldnames=sorted(all_keys))
                    writer.writeheader()
                    
                    for row in self.all_data:
                        row_copy = row.copy()
                        # 处理列表字段
                        if 'images' in row_copy and isinstance(row_copy['images'], list):
                            row_copy['images'] = '; '.join(row_copy['images'])
                        writer.writerow(row_copy)
                
                print(f"✓ CSV文件已保存: {csv_filename}")
            
            return json_filename, csv_filename
            
        except Exception as e:
            print(f"✗ 保存文件失败: {e}")
            return None, None
    
    def merge_files(self, file_patterns):
        """合并文件的主方法"""
        print("QQ空间说说数据合并工具")
        print("=" * 50)
        
        # 加载文件
        files_loaded = self.load_json_files(file_patterns)
        if not files_loaded:
            print("没有找到可加载的文件")
            return
        
        # 去重
        self.remove_duplicates()
        
        # 排序
        self.sort_by_time()
        
        # 统计
        user_stats, time_stats = self.add_statistics()
        
        # 保存
        json_file, csv_file = self.save_merged_data()
        
        print(f"\n" + "=" * 50)
        print(f"✓ 合并完成！")
        print(f"✓ 处理文件数: {len(files_loaded)}")
        print(f"✓ 总记录数: {len(self.all_data)}")
        print(f"✓ 去重数量: {self.duplicate_count}")
        print(f"✓ 用户数量: {len(user_stats)}")
        
        if json_file:
            print(f"✓ 输出文件:")
            print(f"  JSON: {json_file}")
            print(f"  CSV: {csv_file}")


def main():
    merger = QQDataMerger()
    
    print("QQ空间说说数据合并工具")
    print("可以合并多个导出的JSON文件，自动去重和排序")
    print()
    
    # 获取用户输入
    print("请选择操作模式:")
    print("[1] 自动查找当前目录下的所有qq_shuoshuo*.json文件")
    print("[2] 手动指定文件路径")
    
    mode = input("请选择 (1/2): ").strip()
    
    if mode == '1':
        # 自动模式
        patterns = [
            "qq_shuoshuo_*.json",
            "qq_shuoshuo_temp_*.json", 
            "qq_shuoshuo_resume_*.json"
        ]
        
        print("\n搜索文件...")
        all_files = []
        for pattern in patterns:
            files = glob.glob(pattern)
            all_files.extend(files)
        
        if all_files:
            print(f"找到 {len(all_files)} 个文件:")
            for i, file in enumerate(all_files, 1):
                size = os.path.getsize(file)
                print(f"  {i}. {file} ({size:,} 字节)")
            
            confirm = input(f"\n确认合并这些文件? (y/n): ").strip().lower()
            if confirm == 'y':
                merger.merge_files(all_files)
            else:
                print("已取消")
        else:
            print("未找到任何匹配的文件")
    
    elif mode == '2':
        # 手动模式
        files = []
        print("\n请输入文件路径 (每行一个，空行结束):")
        
        while True:
            file_path = input("文件路径: ").strip()
            if not file_path:
                break
            
            if os.path.exists(file_path):
                files.append(file_path)
                print(f"✓ 已添加: {file_path}")
            else:
                print(f"✗ 文件不存在: {file_path}")
        
        if files:
            merger.merge_files(files)
        else:
            print("没有指定有效的文件")
    
    else:
        print("无效选择")


if __name__ == "__main__":
    main()