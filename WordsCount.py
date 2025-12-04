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


# --- 2. 状态颜色函数 (核心修改) ---
def get_pip_stage_color(progress_percentage: float) -> str:
    """
    根据进度百分比 (0.0 to 1.0) 返回 pip 风格的红、黄、绿三段式颜色。
    - 0%-40%: 红色
    - 40%-90%: 黄色
    - 90%-100%: 绿色
    使用 colorama 的预设颜色，兼容性更广。
    """
    if progress_percentage < 0.4:
        # 红色，代表初始阶段
        return f"{colorama.Style.BRIGHT}{colorama.Fore.RED}"
    elif progress_percentage < 0.9:
        # 黄色，代表进行中
        return f"{colorama.Style.BRIGHT}{colorama.Fore.YELLOW}"
    else:
        # 绿色，代表即将完成/成功
        return f"{colorama.Style.BRIGHT}{colorama.Fore.GREEN}"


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
    """遍历目录下的 HTML 文件并统计单词，显示一个 pip 红-黄-绿三段式进度条。"""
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
        """在单独的线程中更新 spinner"""
        while spinner_running:
            pbar.set_description(f"{next(spinner)} Processing files")
            time.sleep(0.1)

    spinner_thread = threading.Thread(target=update_spinner, daemon=True)
    spinner_thread.start()

    try:
        for i, file_path in enumerate(html_files):
            # --- 3. 核心改动：在循环内动态获取当前阶段颜色并更新 bar_format ---
            current_progress = i / file_count
            current_color = get_pip_stage_color(current_progress)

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
        # --- 4. 完成后，强制设置为最终的绿色和完成状态 ---
        final_color = get_pip_stage_color(1.0)  # 100% progress -> green
        pbar.bar_format = ('{desc}{percentage:3.0f}%|' +
                           final_color + '{bar}' + reset_color +
                           '| {n_fmt}/{total_fmt} [{elapsed}]')
        pbar.set_description("✓ Processing complete")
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
