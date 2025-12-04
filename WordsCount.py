import os
import re
from collections import defaultdict

import colorama
from bs4 import BeautifulSoup
from tqdm import tqdm

# --- 1. 初始化 & Pip 风格进度条的美化函数 ---
colorama.init()
reset_color = colorama.Style.RESET_ALL


def get_smooth_gradient_color(progress_percentage: float) -> str:
    """根据进度百分比 (0.0 to 1.0) 计算从红到绿的平滑渐变颜色。"""
    progress_percentage = max(0.0, min(1.0, progress_percentage))
    # 关键帧: 0% -> 红, 50% -> 黄, 100% -> 绿
    if progress_percentage <= 0.5:
        p = progress_percentage * 2
        r, g, b = 255, int(255 * p), 0
    else:
        p = (progress_percentage - 0.5) * 2
        r, g, b = int(255 * (1 - p)), 255, 0
    return f"\x1b[38;2;{r};{g};{b}m"


# --- 2. 内置权威目录 (基于用户提供的 "Short Table of Contents") ---
# 2.1. 带编号的章节
CHAPTERS_BY_NUMBER = {
    "1": "1 Programming Languages Supported by GCC",
    "2": "2 Language Standards Supported by GCC",
    "3": "3 GCC Command Options",
    "4": "4 C Implementation-Defined Behavior",
    "5": "5 C++ Implementation-Defined Behavior",
    "6": "6 Extensions to the C Language Family",
    "7": "7 Built-in Functions Provided by GCC",
    "8": "8 Extensions to the C++ Language",
    "9": "9 GNU Objective-C Features",
    "10": "10 Binary Compatibility",
    "11": "11 gcov—a Test Coverage Program",
    "12": "12 gcov-tool—an Offline Gcda Profile Processing Tool",
    "13": "13 gcov-dump—an Offline Gcda and Gcno Profile Dump Tool",
    "14": "14 lto-dump—Tool for dumping LTO object files.",
    "15": "15 Known Causes of Trouble with GCC",
    "16": "16 Reporting Bugs",
    "17": "17 How To Get Help with GCC",
    "18": "18 Contributing to GCC Development",
}
# 2.2. 无编号的章节
UNNUMBERED_CHAPTERS = [
    "Funding Free Software",
    "The GNU Project and GNU/Linux",
    "GNU General Public License",
    "GNU Free Documentation License",
    "Contributors to GCC",
]
# 2.3. 附录
APPENDIX_TITLE = "Appendix A Indices"
# 2.4. 聚合所有章节到一个有序列表，用于后续按原始顺序输出
ORDERED_CHAPTERS = list(CHAPTERS_BY_NUMBER.values()) + UNNUMBERED_CHAPTERS + [APPENDIX_TITLE]

# --- 3. 章节识别与文件分析 ---
SECTION_PREFIX_RE = re.compile(r"^\s*([A-Z]|\d+)(?:\.\d+)*\s")


def detect_chapter_name_from_soup(soup: BeautifulSoup) -> str | None:
    for level in range(1, 7):
        header = soup.find(f"h{level}")
        if header:
            title_text = " ".join(header.get_text(strip=True).split())
            match = SECTION_PREFIX_RE.match(title_text)
            if match:
                key = match.group(1).upper()
                return CHAPTERS_BY_NUMBER.get(key) if key.isdigit() else (APPENDIX_TITLE if key == "A" else None)
            for unnumbered_title in UNNUMBERED_CHAPTERS:
                if unnumbered_title in title_text:
                    return unnumbered_title
            break
    return None


def analyze_html_file(file_path: str) -> tuple[int, int, int, str | None]:
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        if len(content) < 100: return 0, 0, 0, None

        soup = BeautifulSoup(content, "lxml")
        chapter_name = detect_chapter_name_from_soup(soup)

        code_lines_count = 0
        for sel in ["pre", "div.example", "div.smallexample", "div.verbatim", "div[class*=example]"]:
            for node in soup.select(sel):
                code_lines_count += node.get_text().count("\n")
                node.decompose()
        for selector in ["code", "samp", "kbd", "var", "div.nav-panel", "div.header", "div.footer", ".menu", "nav"]:
            for node in soup.select(selector):
                node.decompose()

        body = soup.select_one("body")
        if not body: return 0, 0, code_lines_count, chapter_name

        text = re.sub(r"\s+", " ", body.get_text(separator=" ").lower()).strip()
        word_count = len(re.findall(r"[a-z']+", text))
        number_count = len(re.findall(r"\b\d+\b", text))
        return word_count, number_count, code_lines_count, chapter_name
    except Exception:
        return 0, 0, 0, None


# --- 4. 主处理流程 ---
def process_directory(directory_path: str):
    if not os.path.isdir(directory_path):
        print(f"[!] Error: The path '{directory_path}' is not a valid directory.")
        return

    print("[*] Discovering HTML files...")
    html_files = [os.path.join(root, fn) for root, _, files in os.walk(directory_path) for fn in files if
                  fn.lower().endswith((".html", ".htm"))]
    file_count = len(html_files)
    if file_count == 0:
        print(f"[!] No HTML files found in '{directory_path}'.")
        return
    print(f"[*] Found {file_count} HTML files. Starting processing...")

    # 初始化统计容器
    chapter_stats = {name: defaultdict(int) for name in ORDERED_CHAPTERS}
    uncategorized_key = "(Other uncategorized files)"
    chapter_stats[uncategorized_key] = defaultdict(int)
    total_word_count, total_number_count, total_code_lines_count = 0, 0, 0

    # --- Pip 风格进度条 ---
    pbar = tqdm(total=file_count, unit='file',
                bar_format="{desc}{percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}{postfix}]")
    FIXED_BAR_WIDTH = 30

    for i, file_path in enumerate(html_files):
        current_progress = (i + 1) / file_count

        # 更新进度条颜色和格式
        bar_color = get_smooth_gradient_color(current_progress)
        filled_len = int(FIXED_BAR_WIDTH * current_progress)
        bar_string = "█" * filled_len + " " * (FIXED_BAR_WIDTH - filled_len)
        pbar.bar_format = f"{{desc}}{{percentage:3.0f}}%|{bar_color}{bar_string}{reset_color}| {{n_fmt}}/{{total_fmt}} [{{elapsed}}<{{remaining}}, {{rate_fmt}}{{postfix}}]"

        w, n, c, chap_name = analyze_html_file(file_path)

        total_word_count += w
        total_number_count += n
        total_code_lines_count += c

        target_key = chap_name if chap_name in chapter_stats else uncategorized_key
        chapter_stats[target_key]["files"] += 1
        chapter_stats[target_key]["words"] += w
        chapter_stats[target_key]["numbers"] += n
        chapter_stats[target_key]["code_lines"] += c

        pbar.set_postfix_str(
            f"Words: {total_word_count:,} | Numbers: {total_number_count:,} | Code Lines: {total_code_lines_count:,}",
            refresh=True)
        pbar.update(1)

    pbar.set_description("✓ Processing complete")
    pbar.close()

    # --- 5. 输出报告 ---
    print(reset_color)
    print("\n" + "=" * 60)
    print("        GCC Full Document Detailed Analysis Results")
    print("=" * 60)
    print(f"Total HTML files processed:      {file_count:,}")
    print(f"Total pure English words count:  {total_word_count:,}")
    print(f"Total numbers count:             {total_number_count:,}")
    print(f"Total lines of code in blocks:   {total_code_lines_count:,}")
    print("=" * 60)

    # 打印报告的辅助函数
    def print_breakdown(title, items_to_print):
        print(f"\n--- {title} ---")
        print(f"{'Chapter Title':<60} {'Files':>7} {'Words':>12} {'Numbers':>10} {'Code Lines':>12}")
        print(f"{'-' * 60:<60} {'-' * 7:>7} {'-' * 12:>12} {'-' * 10:>10} {'-' * 12:>12}")
        for name, stats in items_to_print:
            if stats["files"] == 0: continue
            display_name = name if len(name) <= 58 else name[:55] + "..."
            print(
                f"{display_name:<60} {stats['files']:>7,} {stats['words']:>12,} {stats['numbers']:>10,} {stats['code_lines']:>12,}")

    # 报告 A: 按原始顺序
    # 需要从 ORDERED_CHAPTERS 列表中获取正确的顺序
    original_order_items = [(name, chapter_stats[name]) for name in ORDERED_CHAPTERS]
    # 将 "Other" 文件类别添加到末尾
    if chapter_stats[uncategorized_key]["files"] > 0:
        original_order_items.append((uncategorized_key, chapter_stats[uncategorized_key]))
    print_breakdown("Per-Chapter Breakdown (Original Order)", original_order_items)

    # 报告 B: 按单词量排序
    sorted_by_words_items = sorted(chapter_stats.items(), key=lambda item: item[1]["words"], reverse=True)
    print_breakdown("Per-Chapter Breakdown (Sorted by Word Count)", sorted_by_words_items)

    print("\n" + "=" * 95)
    colorama.deinit()


if __name__ == "__main__":
    docs_folder_path = r"E:\Documents\gcc-15_2"
    process_directory(docs_folder_path)
