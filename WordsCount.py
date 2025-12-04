import os
import re
import time
from bs4 import BeautifulSoup
from tqdm import tqdm


def count_words_in_file(file_path: str) -> int:
    """
    解析单个本地 HTML 文件并统计其中的单词数，排除所有代码部分。
    """
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        if len(content) < 100:
            return 0

        soup = BeautifulSoup(content, "lxml")

        # 1. 移除所有代码和预格式化文本区域
        code_selectors = [
            "pre", "div.example", "div.smallexample", "div.verbatim",
            "div[class*=example]", "code", "samp", "kbd", "var"
        ]
        for selector in code_selectors:
            for node in soup.select(selector):
                node.decompose()

        # 2. 移除导航、页眉、页脚等非内容区域
        non_content_selectors = [
            "div.nav-panel", "div.header", "div.footer", ".menu", "nav"
        ]
        for selector in non_content_selectors:
            for node in soup.select(selector):
                node.decompose()

        # 3. 定位正文区域
        main_content = soup.select_one("#content") or soup.select_one("#document") or soup.body
        if not main_content:
            return 0

        # 4. 提取纯文本
        text = main_content.get_text(separator=" ")

        # 5. 清洗文本并统计单词
        text = re.sub(r"\s+", " ", text).strip()
        words = re.findall(r"[A-Za-z0-9']+", text)

        return len(words)

    except Exception as e:
        # 使用 tqdm.write 来安全地在进度条下方打印错误，避免扰乱显示
        tqdm.write(f"\n[!] Error processing file {os.path.basename(file_path)}: {e}")
        return 0


def process_directory(directory_path: str):
    """
    遍历指定目录下的所有 HTML 文件并统计总单词数，并显示一个 pip 风格的进度条。
    """
    if not os.path.isdir(directory_path):
        print(f"[!] Error: The specified path '{directory_path}' is not a valid directory.")
        return

    print("[*] Discovering HTML files...")
    html_files = []
    for root, _, files in os.walk(directory_path):
        for file in files:
            if file.lower().endswith(('.html', '.htm')):
                html_files.append(os.path.join(root, file))

    if not html_files:
        print(f"[!] No HTML files found in '{directory_path}'.")
        return

    print(f"[*] Found {len(html_files)} HTML files. Starting processing...")

    total_word_count = 0

    # --- tqdm 进度条增强配置 ---
    # 使用 with 语句自动管理进度条的创建和关闭
    # bar_format 控制进度条的样式，添加了速率和时间信息
    with tqdm(total=len(html_files),
              desc="Processing files",
              unit="file",
              ncols=100,  # 控制进度条总宽度
              bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}{postfix}]'
              ) as pbar:
        for file_path in html_files:
            count = count_words_in_file(file_path)
            total_word_count += count

            # 更新进度条
            pbar.update(1)

            # 使用 set_postfix 在进度条右侧动态显示累计单词总数
            pbar.set_postfix_str(f"Total Words: {total_word_count:,}", refresh=True)

    print("\n" + "=" * 45)
    print("      GCC Full Document Word Count Results")
    print("=" * 45)
    print(f"Total HTML files processed: {len(html_files):,}")
    print(f"Total word count (all code excluded): {total_word_count:,}")
    print("=" * 45)


if __name__ == "__main__":
    # --- !!! 请在这里修改为你的 HTML 文件所在的文件夹路径 !!! ---
    docs_folder_path = r"E:\Documents\gcc-15_2"

    process_directory(docs_folder_path)
