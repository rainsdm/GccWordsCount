import os
import re
import time
import threading
import itertools
import math
from bs4 import BeautifulSoup
from tqdm import tqdm
import colorama

# --- 1. 初始化 colorama (跨平台颜色支持) ---
colorama.init()


# --- 2. 颜色插值函数 (核心新增功能) ---
def get_gradient_color(progress_percentage: float) -> str:
    """
    根据进度百分比 (0.0 to 1.0) 计算从黄到绿的渐变色。
    返回 ANSI 转义码以设置终端前景色。
    """
    # 定义起始色 (黄色) 和结束色 (绿色) 的 RGB 值
    start_rgb = (255, 255, 0)  # Yellow
    end_rgb = (0, 255, 0)  # Green

    # 线性插值计算当前进度的 RGB 值
    # lerp(a, b, t) = a + (b - a) * t
    r = int(start_rgb[0] + (end_rgb[0] - start_rgb[0]) * progress_percentage)
    g = int(start_rgb[1] + (end_rgb[1] - start_rgb[1]) * progress_percentage)
    b = int(start_rgb[2] + (end_rgb[2] - start_rgb[2]) * progress_percentage)

    # 返回可以直接在终端打印的 ANSI 24-bit 颜色代码
    return f"\x1b[38;2;{r};{g};{b}m"


def count_words_in_file(file_path: str) -> int:
    """解析单个本地 HTML 文件并统计其中的单词数，排除所有代码部分。"""
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        if len(content) < 100: return 0
        soup = BeautifulSoup(content, "lxml")
        for selector in ["pre", "div.example", "div.smallexample", "div.verbatim",
                         "div[class*=example]", "code", "samp", "kbd", "var"]:
            for node in soup.select(selector): node.decompose()
        for selector in ["div.nav-panel", "div.header", "div.footer", ".menu", "nav"]:
            for node in soup.select(selector): node.decompose()
        main_content = soup.select_one("#content") or soup.select_one("#document") or soup.body
        if not main_content: return 0
        text = main_content.get_text(separator=" ")
        text = re.sub(r"\s+", " ", text).strip()
        words = re.findall(r"[A-Za-z0-9']+", text)
        return len(words)
    except Exception as e:
        tqdm.write(f"\n[!] Error processing file {os.path.basename(file_path)}: {e}")
        return 0


def process_directory(directory_path: str):
    """遍历目录下的 HTML 文件并统计单词，显示一个带颜色渐变的 pip 风格进度条。"""
    if not os.path.isdir(directory_path):
        print(f"[!] Error: The path '{directory_path}' is not a valid directory.")
        return

    print("[*] Discovering HTML files...")
    html_files = [os.path.join(root, file) for root, _, files in os.walk(directory_path)
                  for file in files if file.lower().endswith(('.html', '.htm'))]

    if not html_files:
        print(f"[!] No HTML files found in '{directory_path}'.")
        return
    file_count = len(html_files)
    print(f"[*] Found {file_count} HTML files. Starting processing...")

    total_word_count = 0
    spinner = itertools.cycle(['-', '\\', '|', '/'])
    spinner_running = True
    reset_color = colorama.Style.RESET_ALL

    # --- 3. 初始化 tqdm 实例 ---
    # bar_format 初始为空，我们将在循环中动态设置它
    pbar = tqdm(total=file_count, unit='file', ncols=120, ascii=" █")

    def update_spinner():
        """在单独的线程中更新 spinner"""
        while spinner_running:
            # 动态生成描述，但颜色将在主循环中处理
            pbar.set_description(f"{next(spinner)} Processing files")
            time.sleep(0.1)

    spinner_thread = threading.Thread(target=update_spinner, daemon=True)
    spinner_thread.start()

    try:
        for i, file_path in enumerate(html_files):
            # --- 4. 核心改动：在循环内动态更新 bar_format ---
            current_progress = i / file_count
            current_color = get_gradient_color(current_progress)

            pbar.bar_format = ('{desc}{percentage:3.0f}%|' +
                               current_color + '{bar}' + reset_color +
                               '| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}{postfix}]')

            # 执行实际工作
            count = count_words_in_file(file_path)
            total_word_count += count

            # 更新进度条
            pbar.update(1)
            pbar.set_postfix_str(f"Words: {total_word_count:,}", refresh=True)

    finally:
        spinner_running = False
        spinner_thread.join(timeout=0.2)
        # --- 5. 完成后，设置最终的绿色和完成状态 ---
        final_color = get_gradient_color(1.0)  # 100% progress -> green
        pbar.bar_format = ('{desc}{percentage:3.0f}%|' +
                           final_color + '{bar}' + reset_color +
                           '| {n_fmt}/{total_fmt} [{elapsed}]')
        pbar.set_description("✓ Processing complete")
        pbar.refresh()  # 刷新以显示最终格式
        pbar.close()

    print(reset_color)
    print("=" * 50)
    print("      GCC Full Document Word Count Results")
    print("=" * 50)
    print(f"Total HTML files processed: {file_count:,}")
    print(f"Total word count (code excluded): {total_word_count:,}")
    print("=" * 50)
    colorama.deinit()


if __name__ == "__main__":
    docs_folder_path = r"E:\Documents\gcc-15_2"
    process_directory(docs_folder_path)
