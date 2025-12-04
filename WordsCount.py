import os
import re
from bs4 import BeautifulSoup
from tqdm import tqdm  # 用于显示进度条


def count_words_in_file(file_path: str) -> int:
    """
    解析单个本地 HTML 文件并统计其中的单词数，排除所有代码部分。
    """
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        # 如果文件内容过少，直接跳过，提高效率
        if len(content) < 100:
            return 0

        soup = BeautifulSoup(content, "lxml")

        # 1. 移除所有代码和预格式化文本区域
        # 包含了块级和行内的所有已知代码标签
        code_selectors = [
            "pre", "div.example", "div.smallexample", "div.verbatim",
            "div[class*=example]", "code", "samp", "kbd", "var"
        ]
        for selector in code_selectors:
            for node in soup.select(selector):
                node.decompose()  # 从文档树中移除该节点

        # 2. 移除导航、页眉、页脚等非内容区域
        non_content_selectors = [
            "div.nav-panel", "div.header", "div.footer", ".menu", "nav"
        ]
        for selector in non_content_selectors:
            for node in soup.select(selector):
                node.decompose()

        # 3. 定位正文区域，优先选择 #content 或 #document
        main_content = soup.select_one("#content") or soup.select_one("#document") or soup.body
        if not main_content:
            return 0  # 如果没有找到主要内容区域，则认为此文件没有可统计的单词

        # 4. 提取纯文本
        text = main_content.get_text(separator=" ")

        # 5. 清洗文本并统计单词
        text = re.sub(r"\s+", " ", text).strip()  # 将多个空白符合并为一个空格
        words = re.findall(r"[A-Za-z0-9']+", text)  # 匹配包含字母、数字和撇号的单词

        return len(words)

    except Exception as e:
        # 在文件名过长或其他读取错误时，打印错误信息但继续执行
        print(f"\n[!] Error processing file {os.path.basename(file_path)}: {e}")
        return 0


def process_directory(directory_path: str):
    """
    遍历指定目录下的所有 HTML 文件并统计总单词数。
    """
    if not os.path.isdir(directory_path):
        print(f"[!] Error: The specified path '{directory_path}' is not a valid directory.")
        return

    # 递归查找所有 .html 或 .htm 文件
    html_files = []
    for root, _, files in os.walk(directory_path):
        for file in files:
            if file.lower().endswith(('.html', '.htm')):
                html_files.append(os.path.join(root, file))

    if not html_files:
        print(f"[!] No HTML files found in '{directory_path}'.")
        return

    print(f"[*] Found {len(html_files)} HTML files to process.")

    total_word_count = 0

    # 使用 tqdm 创建一个进度条，让等待过程不那么枯燥
    with tqdm(total=len(html_files), desc="Processing HTML files", unit="file") as pbar:
        for file_path in html_files:
            count = count_words_in_file(file_path)
            total_word_count += count
            pbar.update(1)
            # 可以在这里更新进度条的后缀信息，如果需要的话
            # pbar.set_postfix_str(f"Total: {total_word_count:,}")

    print("\n" + "=" * 45)
    print("      GCC Full Document Word Count Results")
    print("=" * 45)
    print(f"Total HTML files processed: {len(html_files):,}")
    print(f"Total word count (all code excluded): {total_word_count:,}")
    print("=" * 45)


if __name__ == "__main__":
    docs_folder_path = r"E:\Documents\gcc-15_2"
    '''gcc文档所在路径'''

    process_directory(docs_folder_path)

