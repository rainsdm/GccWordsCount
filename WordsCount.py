import os
import re
import time
import threading
import itertools
from bs4 import BeautifulSoup
from tqdm import tqdm
import colorama

# --- 1. 初始化 colorama ---
colorama.init()


# --- 2. 高级多点渐变颜色函数 (核心升级) ---
def get_smooth_gradient_color(progress_percentage: float) -> str:
    """
    根据进度百分比 (0.0 to 1.0) 计算从红->黄->绿的平滑渐变色。
    - 0.0:   纯红 (255, 0, 0)
    - 0.5:   纯黄 (255, 255, 0)
    - 1.0:   纯绿 (0, 255, 0)

    在每个区间内进行线性插值，以实现丝滑过渡。
    """
    # 定义关键颜色点 (Keyframes)
    keyframes = {
        0.0: (255, 0, 0),  # Red
        0.5: (255, 255, 0),  # Yellow
        1.0: (0, 255, 0)  # Green
    }

    # 找到当前进度所在的颜色区间
    if progress_percentage <= 0.5:
        start_progress, end_progress = 0.0, 0.5
        start_rgb, end_rgb = keyframes[0.0], keyframes[0.5]
    else:
        start_progress, end_progress = 0.5, 1.0
        start_rgb, end_rgb = keyframes[0.5], keyframes[1.0]

    # 在当前区间内计算标准化的进度 (0.0 to 1.0)
    # 这是实现平滑过渡的关键数学步骤
    range_progress = (progress_percentage - start_progress) / (end_progress - start_progress)

    # 对 RGB 的每个通道进行线性插值
    r = int(start_rgb[0] + (end_rgb[0] - start_rgb[0]) * range_progress)
    g = int(start_rgb[1] + (end_rgb[1] - start_rgb[1]) * range_progress)
    b = int(start_rgb[2] + (end_rgb[2] - start_rgb[2]) * range_progress)

    # 返回可以在现代终端打印的 ANSI 24-bit 颜色代码
    return f"\x1b[38;2;{r};{g};{b}m"


def count_words_in_file(file_path: str) -> int:
    """解析单个本地 HTML 文件并统计其中的单词数，排除所有代码部分。"""
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        if len(content) < 100: return 0
        soup = BeautifulSoup(content, "lxml")
        for selector in ["pre", "code", "samp", "kbd", "var"]:
            for node in soup.select(selector): node.decompose()
        for selector in ["div.nav-panel", "div.header", "div.footer", ".menu", "nav"]:
            for node in soup.select(selector): node.decompose()
        main_content = soup.select_one("body")
        if not main_content: return 0
        text = main_content.get_text(separator=" ")
        text = re.sub(r"\s+", " ", text).strip()
        words = re.findall(r"[A-Za-z0-9']+", text)
        return len(words)
    except Exception as e:
        tqdm.write(f"\n[!] Error processing file {os.path.basename(file_path)}: {e}")
        return 0


def process_directory(directory_path: str):
    """遍历目录下的 HTML 文件并统计单词，显示一个平滑颜色渐变的 pip 风格进度条。"""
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

    pbar = tqdm(total=file_count, unit='file', ncols=120, ascii=" █")

    def update_spinner():
        while spinner_running:
            pbar.set_description(f"{next(spinner)} Processing files")
            time.sleep(0.1)

    spinner_thread = threading.Thread(target=update_spinner, daemon=True)
    spinner_thread.start()

    try:
        for i, file_path in enumerate(html_files):
            # --- 3. 循环内动态更新 bar_format ---
            current_progress = i / file_count
            current_color = get_smooth_gradient_color(current_progress)

            pbar.bar_format = ('{desc}{percentage:3.0f}%|' +
                               current_color + '{bar}' + reset_color +
                               '| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}{postfix}]')

            count = count_words_in_file(file_path)
            total_word_count += count

            pbar.update(1)
            pbar.set_postfix_str(f"Words: {total_word_count:,}", refresh=True)

    finally:
        spinner_running = False
        spinner_thread.join(timeout=0.2)
        final_color = get_smooth_gradient_color(1.0)  # 确保最后是纯绿色
        pbar.bar_format = ('{desc}{percentage:3.0f}%|' +
                           final_color + '{bar}' + reset_color +
                           '| {n_fmt}/{total_fmt} [{elapsed}]')
        pbar.set_description("✓ Processing complete")
        # 多一次刷新确保最终状态正确显示
        pbar.refresh()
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
