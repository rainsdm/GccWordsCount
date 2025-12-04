import os
import re
import time
import threading
import itertools
from bs4 import BeautifulSoup
from tqdm import tqdm
import colorama

# --- 初始化和颜色函数 (无任何改动) ---
colorama.init()


def get_smooth_gradient_color(progress_percentage: float) -> str:
    progress_percentage = max(0.0, min(1.0, progress_percentage))
    keyframes = {0.0: (255, 0, 0), 0.5: (255, 255, 0), 1.0: (0, 255, 0)}
    if progress_percentage <= 0.5:
        start_progress, end_progress, start_rgb, end_rgb = 0.0, 0.5, keyframes[0.0], keyframes[0.5]
    else:
        start_progress, end_progress, start_rgb, end_rgb = 0.5, 1.0, keyframes[0.5], keyframes[1.0]
    range_progress = (progress_percentage - start_progress) / (end_progress - start_progress)
    r = int(start_rgb[0] + (end_rgb[0] - start_rgb[0]) * range_progress)
    g = int(start_rgb[1] + (end_rgb[1] - start_rgb[1]) * range_progress)
    b = int(start_rgb[2] + (end_rgb[2] - start_rgb[2]) * range_progress)
    return f"\x1b[38;2;{r};{g};{b}m"


# --- 文件分析函数 (无任何改动) ---
def analyze_html_file(file_path: str) -> tuple[int, int, int]:
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        if len(content) < 100: return 0, 0, 0

        soup = BeautifulSoup(content, "lxml")
        code_lines_count = sum(block.get_text().count('\n') for block in soup.select("pre, code"))

        for selector in ["pre", "code", "samp", "kbd", "var", "div.nav-panel", "div.header", "div.footer", ".menu",
                         "nav"]:
            for node in soup.select(selector): node.decompose()

        main_content = soup.select_one("body")
        if not main_content: return 0, 0, 0

        text = re.sub(r"\s+", " ", main_content.get_text(separator=" ").lower()).strip()
        return len(re.findall(r"[a-z']+", text)), len(re.findall(r"\b\d+\b", text)), code_lines_count

    except Exception as e:
        tqdm.write(f"\n[!] Error processing file {os.path.basename(file_path)}: {e}")
        return 0, 0, 0


# --- 主处理函数 (核心修改点) ---
def process_directory(directory_path: str):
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

    total_word_count, total_number_count, total_code_lines_count = 0, 0, 0
    spinner = itertools.cycle(['-', '\\', '|', '/'])
    spinner_running = True
    reset_color = colorama.Style.RESET_ALL
    FIXED_BAR_WIDTH = 30

    # --- 核心修改点 1: 初始化时使用一个不包含自定义占位符的合法 bar_format ---
    # 我们用一个空的 {bar} 字段，因为它不会显示任何东西，但能通过tqdm的检查。
    pbar = tqdm(total=file_count, unit='file',
                bar_format="{desc}{percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}{postfix}]"
                )

    def update_spinner():
        while spinner_running:
            pbar.set_description(f"{next(spinner)} Processing files")
            time.sleep(0.1)

    spinner_thread = threading.Thread(target=update_spinner, daemon=True)
    spinner_thread.start()

    try:
        for i, file_path in enumerate(html_files):
            # i 从 0 开始，所以 i+1 是当前文件数
            current_progress = (i + 1) / file_count
            current_color = get_smooth_gradient_color(current_progress)

            # --- 核心修改点 2: 现在我们手动构建并替换整个 bar_format ---
            filled_len = int(FIXED_BAR_WIDTH * current_progress)
            bar_string = "█" * filled_len + " " * (FIXED_BAR_WIDTH - filled_len)

            # 我们将手动构建的彩色进度条直接放入格式化字符串中
            # 注意这里不再使用占位符，而是直接拼接字符串
            colored_bar = f"{current_color}{bar_string}{reset_color}"
            pbar.bar_format = f"{{desc}}{{percentage:3.0f}}%|{colored_bar}| {{n_fmt}}/{{total_fmt}} [{{elapsed}}<{{remaining}}, {{rate_fmt}}{{postfix}}]"

            word_count, number_count, code_lines = analyze_html_file(file_path)
            total_word_count += word_count
            total_number_count += number_count
            total_code_lines_count += code_lines

            pbar.update(1)
            postfix_str = f"Words: {total_word_count:,} | Numbers: {total_number_count:,} | Code Lines: {total_code_lines_count:,}"
            pbar.set_postfix_str(postfix_str, refresh=True)

    finally:
        spinner_running = False
        spinner_thread.join(timeout=0.2)

        pbar.set_description("✓ Processing complete")

        # 确保在关闭前，进度条是100%填满的状态
        if pbar.n < pbar.total:
            pbar.update(pbar.total - pbar.n)

        # 构建最终的100%绿色进度条
        final_color = get_smooth_gradient_color(1.0)
        final_bar_string = "█" * FIXED_BAR_WIDTH
        colored_final_bar = f"{final_color}{final_bar_string}{reset_color}"
        pbar.bar_format = f"{{desc}}{{percentage:3.0f}}%|{colored_final_bar}| {{n_fmt}}/{{total_fmt}} [{{elapsed}}, {{rate_fmt}}{{postfix}}]"

        pbar.refresh()
        pbar.close()

    # --- 最终输出报告 (无任何改动) ---
    print(reset_color)
    print("=" * 60)
    print("        GCC Full Document Detailed Analysis Results")
    print("=" * 60)
    print(f"Total HTML files processed:      {file_count:,}")
    print("-" * 60)
    print(f"Total pure English words count:  {total_word_count:,}")
    print(f"Total numbers count:             {total_number_count:,}")
    print(f"Total lines of code in blocks:   {total_code_lines_count:,}")
    print("=" * 60)
    colorama.deinit()


if __name__ == "__main__":
    docs_folder_path = r"E:\Documents\gcc-15_2"
    process_directory(docs_folder_path)
