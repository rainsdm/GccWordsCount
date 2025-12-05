# WordsCount v1.2-snap.2
import os
import re
import csv
import colorama
from collections import Counter, defaultdict
from bs4 import BeautifulSoup
from tqdm import tqdm

# --- 1. 初始化 & v1.1 的 Pip 风格进度条美化函数 ---
colorama.init()
reset_color = colorama.Style.RESET_ALL


def get_smooth_gradient_color(progress_percentage: float) -> str:
    """根据进度百分比 (0.0 to 1.0) 计算从红到绿的平滑渐变颜色。"""
    p = max(0.0, min(1.0, progress_percentage))
    r, g, b = (int(255 * (1 - p) * 2), 255, 0) if p > 0.5 else (255, int(255 * p * 2), 0)
    return f"\x1b[38;2;{r};{g};{b}m"


# --- 2. 内置 v1.1 的权威章节目录 ---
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
UNNUMBERED_CHAPTERS = ["Funding Free Software", "The GNU Project and GNU/Linux", "GNU General Public License", "GNU Free Documentation License", "Contributors to GCC"]
APPENDIX_TITLE = "Appendix A Indices"
ORDERED_CHAPTERS = list(CHAPTERS_BY_NUMBER.values()) + UNNUMBERED_CHAPTERS + [APPENDIX_TITLE]
SECTION_PREFIX_RE = re.compile(r"^\s*([A-Z]|\d+)(?:\.\d+)*\s")


# --- 3. 核心分析函数 (增强版) ---
def analyze_html_file(file_path: str) -> tuple[int, int, int, str | None, list[str]]:
    """
    分析单个HTML文件, 返回 v1.1 和 v1.2 所需的所有数据。
    返回: (单词数, 数字数, 代码行数, 章节名, [单词列表])
    """
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            soup = BeautifulSoup(f.read(), "lxml")

        # 章节名识别 (来自 v1.1)
        chapter_name = None
        for level in range(1, 7):
            header = soup.find(f"h{level}")
            if header:
                title_text = " ".join(header.get_text(strip=True).split())
                match = SECTION_PREFIX_RE.match(title_text)
                if match:
                    key = match.group(1).upper()
                    chapter_name = CHAPTERS_BY_NUMBER.get(key) if key.isdigit() else (
                        APPENDIX_TITLE if key == "A" else None)
                for un_title in UNNUMBERED_CHAPTERS:
                    if un_title in title_text: chapter_name = un_title
                break

        body_content = soup.find('body')
        if not body_content: return 0, 0, 0, chapter_name, []

        # 代码行数统计 (来自 v1.1)
        code_lines_count = 0
        for sel in ["pre", "div.example", "div.smallexample", "div.verbatim", "div[class*=example]"]:
            for node in body_content.select(sel):
                code_lines_count += node.get_text().count("\n")
                node.decompose()

        # 移除行内代码及非正文内容
        for selector in ["code", "samp", "kbd", "var", "nav", "header", "footer", "aside", ".menu"]:
            for node in body_content.select(selector):
                node.decompose()

        text = body_content.get_text(separator=' ', strip=True).lower()

        # 统计单词和数字 (来自 v1.1)
        word_count = len(re.findall(r"[a-z']+", text))
        number_count = len(re.findall(r"\b\d+\b", text))

        # 提取单词列表 (来自 v1.2)
        words_list = re.findall(r"[a-z]+(?:['\-]?[a-z]+)*", text)

        return word_count, number_count, code_lines_count, chapter_name, words_list

    except Exception:
        return 0, 0, 0, None, []


# --- 4. 报告生成函数 ---
def generate_csv_report(word_counter):
    """根据词频统计结果生成CSV文件 (来自 v1.2)。"""
    if not word_counter:
        print("\n[Warning] No words found to generate a frequency report.")
        return

    csv_filename = "word_frequency_report_v1.2.csv"
    header = ['ID', 'Word', 'Count', 'Frequency (%)', 'Notes/Definition', 'Is_Keep']
    sorted_word_counts = word_counter.most_common()
    total_word_count = sum(word_counter.values())

    try:
        with open(csv_filename, 'w', newline='', encoding="utf-8") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(header)
            for index, (word, count) in enumerate(sorted_word_counts, start=1):
                frequency = (count / total_word_count) * 100
                writer.writerow([index, word, count, f"{frequency:.4f}%", '', ''])
        print(f"\n[Success] Word frequency report generated: '{csv_filename}'")
    except Exception as e:
        print(f"\n[Error] Failed to write CSV file: {e}")


# --- 5. 主处理流程 (合并版) ---
def process_directory(directory_path: str):
    print("[*] Discovering HTML files...")
    html_files = [os.path.join(r, fn) for r, _, fs in os.walk(directory_path) for fn in fs if
                  fn.lower().endswith(".html")]
    if not html_files:
        print(f"[!] No HTML files found in '{directory_path}'.")
        return

    print(f"[*] Found {len(html_files)} HTML files. Starting full analysis...")

    # 初始化 v1.1 和 v1.2 的数据容器
    chapter_stats = {name: defaultdict(int) for name in ORDERED_CHAPTERS}
    uncategorized_key = "(Other uncategorized files)"
    chapter_stats[uncategorized_key] = defaultdict(int)
    global_word_counter = Counter()

    # --- v1.1 的 Pip 风格进度条 ---
    pbar = tqdm(total=len(html_files), unit='file',
                bar_format="{desc}{percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]")
    FIXED_BAR_WIDTH = 30

    for i, file_path in enumerate(html_files):
        # 统一分析
        w, n, c, chap_name, words_list = analyze_html_file(file_path)

        # 更新 v1.1 数据
        target_key = chap_name if chap_name in chapter_stats else uncategorized_key
        chapter_stats[target_key]["files"] += 1
        chapter_stats[target_key]["words"] += w
        chapter_stats[target_key]["numbers"] += n
        chapter_stats[target_key]["code_lines"] += c

        # 更新 v1.2 数据
        global_word_counter.update(words_list)

        # 更新进度条
        current_progress = (i + 1) / len(html_files)
        bar_color = get_smooth_gradient_color(current_progress)
        bar_string = "█" * int(FIXED_BAR_WIDTH * current_progress) + " " * (
                    FIXED_BAR_WIDTH - int(FIXED_BAR_WIDTH * current_progress))
        pbar.bar_format = f"{{desc}}{{percentage:3.0f}}%|{bar_color}{bar_string}{reset_color}| {{n_fmt}}/{{total_fmt}} [{{elapsed}}<{{remaining}}]"
        pbar.update(1)

    pbar.set_description("✓ Analysis complete")
    pbar.close()

    # --- 6. 输出所有报告 ---
    print(reset_color)

    # 6.1 输出 v1.1 的章节统计报告
    def print_chapter_breakdown(title, items):
        print(f"\n--- {title} ---")
        print(f"{'Chapter Title':<60} {'Files':>7} {'Words':>12} {'Numbers':>10} {'Code Lines':>12}")
        print(f"{'-' * 60:<60} {'-' * 7:>7} {'-' * 12:>12} {'-' * 10:>10} {'-' * 12:>12}")
        for name, stats in items:
            if stats["files"] == 0: continue
            display_name = name if len(name) <= 58 else name[:55] + "..."
            print(
                f"{display_name:<60} {stats['files']:>7,} {stats['words']:>12,} {stats['numbers']:>10,} {stats['code_lines']:>12,}")

    original_order_items = [(name, chapter_stats[name]) for name in ORDERED_CHAPTERS]
    if chapter_stats[uncategorized_key]["files"] > 0:
        original_order_items.append((uncategorized_key, chapter_stats[uncategorized_key]))
    print_chapter_breakdown("Per-Chapter Breakdown (Original Order)", original_order_items)

    sorted_by_words_items = sorted(chapter_stats.items(), key=lambda item: item[1]["words"], reverse=True)
    print_chapter_breakdown("Per-Chapter Breakdown (Sorted by Word Count)", sorted_by_words_items)

    print("\n" + "=" * 95)

    # 6.2 生成 v1.2 的词频 CSV 报告
    generate_csv_report(global_word_counter)

    colorama.deinit()


if __name__ == "__main__":
    docs_folder_path = r"E:\Documents\gcc-15_2"
    process_directory(docs_folder_path)
