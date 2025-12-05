import csv
import os
import re
import shutil
import sys
import tarfile
from collections import Counter, defaultdict

import colorama
import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

# --- 0. User Configuration ---
# <<--- 在这里配置GCC版本和路径 ---
GCC_VERSION = "15.2.0"
BASE_PATH = r"E:\Documents\gcc"
# --->>

# --- 自動生成路徑和URL ---
ARCHIVE_URL = f"https://gcc.gnu.org/onlinedocs/gcc-{GCC_VERSION}/gcc-html.tar.gz"
DOWNLOAD_TARGET_PATH = os.path.join(BASE_PATH, f"gcc-{GCC_VERSION}-gcc-html.tar.gz")
# The archive extracts into a 'gcc/' subfolder. The final path will be versioned.
EXTRACT_TARGET_FOLDER = os.path.join(BASE_PATH, f"gcc-{GCC_VERSION}-docs")

# --- 1. Initialization & UI Enhancement Functions ---
colorama.init()
reset_color = colorama.Style.RESET_ALL


def print_header(step: int, total_steps: int, title: str):
    """Prints a standardized, visually distinct header for each major step."""
    print("\n" + "=" * 80)
    print(f"--- [Step {step}/{total_steps}] {title} ---")
    print("=" * 80)


def get_smooth_gradient_color(p): p = max(0., min(1., p));r, g, b = (int(255 * (1 - p) * 2), 255, 0) if p > 0.5 else (
    255, int(255 * p * 2), 0);return f"\x1b[38;2;{r};{g};{b}m"


# --- 2. Authoritative Chapter Definitions ---
CHAPTERS_BY_NUMBER = {"1": "1 Programming Languages Supported by GCC", "2": "2 Language Standards Supported by GCC",
                      "3": "3 GCC Command Options", "4": "4 C Implementation-Defined Behavior",
                      "5": "5 C++ Implementation-Defined Behavior", "6": "6 Extensions to the C Language Family",
                      "7": "7 Built-in Functions Provided by GCC", "8": "8 Extensions to the C++ Language",
                      "9": "9 GNU Objective-C Features", "10": "10 Binary Compatibility",
                      "11": "11 gcov—a Test Coverage Program",
                      "12": "12 gcov-tool—an Offline Gcda Profile Processing Tool",
                      "13": "13 gcov-dump—an Offline Gcda and Gcno Profile Dump Tool",
                      "14": "14 lto-dump—Tool for dumping LTO object files.",
                      "15": "15 Known Causes of Trouble with GCC", "16": "16 Reporting Bugs",
                      "17": "17 How To Get Help with GCC", "18": "18 Contributing to GCC Development"}
UNNUMBERED_CHAPTERS = ["Funding Free Software", "The GNU Project and GNU/Linux", "GNU General Public License",
                       "GNU Free Documentation License", "Contributors to GCC"]
APPENDIX_TITLE = "Appendix A Indices"
ORDERED_CHAPTERS = list(CHAPTERS_BY_NUMBER.values()) + UNNUMBERED_CHAPTERS + [APPENDIX_TITLE]
SECTION_PREFIX_RE = re.compile(r"^\s*([A-Z]|\d+)(?:\.\d+)*\s")


# --- 3. Core Analysis & Report Generation Functions ---
def analyze_html_file(file_path: str) -> tuple[int, int, int, str | None, list[str]]:
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            soup = BeautifulSoup(f.read(), "lxml")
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
        code_lines_count = 0
        for sel in ["pre", "div.example", "div.smallexample", "div.verbatim", "div[class*=example]"]:
            for node in body_content.select(sel): code_lines_count += node.get_text().count("\n"); node.decompose()
        for selector in ["code", "samp", "kbd", "var", "nav", "header", "footer", "aside", ".menu"]:
            for node in body_content.select(selector): node.decompose()
        text = body_content.get_text(strip=True).lower()
        word_count = len(re.findall(r"[a-z']+", text))
        number_count = len(re.findall(r"\b\d+\b", text))
        words_list = re.findall(r"[a-z]+(?:['\-]?[a-z]+)*", text)
        return word_count, number_count, code_lines_count, chapter_name, words_list
    except(IOError, UnicodeDecodeError):
        return 0, 0, 0, None, []


def generate_csv_report(word_counter):
    if not word_counter: print("\n[Warning] No words found to generate a frequency report.");return
    csv_filename = f"word_frequency_report_v1.3.1_gcc_{GCC_VERSION}.csv"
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
    except IOError as e:
        print(f"\n[Error] Failed to write CSV file '{csv_filename}': {e}")


def print_chapter_breakdown(title, items):
    print(f"\n--- {title} ---")
    print(f"{'Chapter Title':<60} {'Files':>7} {'Words':>12} {'Numbers':>10} {'Code Lines':>12}")
    print(f"{'-' * 60:<60} {'-' * 7:>7} {'-' * 12:>12} {'-' * 10:>10} {'-' * 12:>12}")
    for name, stats in items:
        if stats["files"] == 0: continue
        display_name = name if len(name) <= 58 else name[:55] + "..."
        print(
            f"{display_name:<60} {stats['files']:>7,} {stats['words']:>12,} {stats['numbers']:>10,} {stats['code_lines']:>12,}")


# --- 4. Main Analysis Process (process_directory) ---
def process_directory(directory_path: str):
    print(f"[*] Discovering HTML files in '{directory_path}'...")
    html_files = [os.path.join(r, fn) for r, _, fs in os.walk(directory_path) for fn in fs if
                  fn.lower().endswith((".html", ".htm"))]
    if not html_files: print(f"[Error] No HTML files found in the directory.");return
    file_count = len(html_files)
    print(f"[*] Found {file_count} HTML files. Starting analysis...")

    chapter_stats = {name: defaultdict(int) for name in ORDERED_CHAPTERS}
    uncategorized_key = "(Other uncategorized files)"
    chapter_stats[uncategorized_key] = defaultdict(int)
    global_word_counter = Counter()

    fixed_bar_width = 30
    pbar_format = f"{{desc}}{{percentage:3.0f}}%|{{bar:{fixed_bar_width}}}| {{n_fmt}}/{{total_fmt}}"

    print()  # Add a newline before the progress bar
    with tqdm(total=file_count, unit='file', bar_format=pbar_format, ncols=80) as pbar:
        for i, file_path in enumerate(html_files):
            w, n, c, chap_name, words_list = analyze_html_file(file_path)
            target_key = chap_name if chap_name in chapter_stats else uncategorized_key
            chapter_stats[target_key]["files"] += 1
            chapter_stats[target_key]["words"] += w
            chapter_stats[target_key]["numbers"] += n
            chapter_stats[target_key]["code_lines"] += c
            global_word_counter.update(words_list)

            p = (i + 1) / file_count
            bar_color = get_smooth_gradient_color(p)
            pbar.bar_format = f"Analyzing...{{percentage:3.0f}}%|{bar_color}{{bar}}{reset_color}| {{n_fmt}}/{{total_fmt}} [{{elapsed}}<{{remaining}}, {{rate_fmt}}] "
            pbar.update(1)

    # Clear the completed progress bar line
    sys.stdout.write("\r" + " " * 85 + "\r")
    sys.stdout.flush()
    print("[Success] Analysis complete.")

    original_order_items = [(name, chapter_stats[name]) for name in ORDERED_CHAPTERS]
    if chapter_stats[uncategorized_key]["files"] > 0: original_order_items.append(
        (uncategorized_key, chapter_stats[uncategorized_key]))
    print_chapter_breakdown("Per-Chapter Breakdown (Original Order)", original_order_items)

    sorted_by_words_items = sorted(chapter_stats.items(), key=lambda item: item[1]["words"], reverse=True)
    print_chapter_breakdown("Per-Chapter Breakdown (Sorted by Word Count)", sorted_by_words_items)

    generate_csv_report(global_word_counter)


# --- 5. Automation Pipeline Functions ---
def download_archive():
    if os.path.exists(DOWNLOAD_TARGET_PATH):
        print(f"[Info] Archive '{os.path.basename(DOWNLOAD_TARGET_PATH)}' already exists. Skipping download.")
        return True

    print(f"[*] Target: {ARCHIVE_URL}")
    try:
        response = requests.get(ARCHIVE_URL, stream=True)
        response.raise_for_status()
        total_size = int(response.headers.get('content-length', 0))

        print()  # Add a newline before the progress bar
        with open(DOWNLOAD_TARGET_PATH, 'wb') as f, tqdm(desc=f"Downloading", total=total_size, unit='B',
                                                         unit_scale=True, unit_divisor=1024, ncols=80) as bar:
            for chunk in response.iter_content(chunk_size=8192): f.write(chunk); bar.update(len(chunk))

        print(f"{reset_color}\n[Success] Downloaded archive to '{DOWNLOAD_TARGET_PATH}'")
        return True
    except requests.exceptions.RequestException as e:
        print(f"{reset_color}\n[Error] Failed to download file: {e}")
        return False


def extract_archive():
    if not os.path.exists(DOWNLOAD_TARGET_PATH):
        print(f"[Error] Archive not found at '{DOWNLOAD_TARGET_PATH}'. Cannot extract.")
        return False

    if os.path.exists(EXTRACT_TARGET_FOLDER):
        print(f"[!] Found existing directory: '{EXTRACT_TARGET_FOLDER}'. Removing it for a clean extraction.")
        try:
            shutil.rmtree(EXTRACT_TARGET_FOLDER)
        except OSError as e:
            print(f"[Error] Failed to remove existing directory: {e}")
            return False

    print(f"[*] Extracting '{os.path.basename(DOWNLOAD_TARGET_PATH)}'...")
    try:
        with tarfile.open(DOWNLOAD_TARGET_PATH, "r:gz") as tar:
            members = tar.getmembers()
            print()  # Add a newline before the progress bar
            with tqdm(total=len(members), desc="Extracting", unit="file", ncols=80) as pbar:
                for member in members:
                    tar.extract(member, path=BASE_PATH, filter='data')
                    pbar.update(1)

        # The archive extracts to a folder named 'gcc'. Rename it to our versioned name.
        default_extracted_name = os.path.join(BASE_PATH, 'gcc')
        if os.path.isdir(default_extracted_name): os.rename(default_extracted_name, EXTRACT_TARGET_FOLDER)

        print(f"{reset_color}\n[Success] Extracted files to '{EXTRACT_TARGET_FOLDER}'")
        return True
    except tarfile.TarError as e:
        print(f"{reset_color}\n[Error] Failed to extract tar.gz file: {e}")
        return False


# --- 6. Main Execution ---
def run_automated_pipeline():
    print("--- GCC Documentation Analysis Pipeline v1.3 ---")
    total_steps = 3

    # Step 1: Download
    print_header(1, total_steps, "Downloading Archive")
    if not download_archive(): return

    # Step 2: Extract
    print_header(2, total_steps, "Extracting Archive")
    if not extract_archive(): return

    # Step 3: Analyze
    print_header(3, total_steps, "Analyzing Content")
    if os.path.isdir(EXTRACT_TARGET_FOLDER):
        process_directory(EXTRACT_TARGET_FOLDER)
    else:
        print(f"[Fatal] Analysis failed. The directory '{EXTRACT_TARGET_FOLDER}' does not exist.")
        return

    print("\n" + "=" * 80)
    print("--- Pipeline Finished ---")
    print("[Success] All steps completed successfully.")
    print("=" * 80)


if __name__ == "__main__":
    try:
        os.makedirs(BASE_PATH, exist_ok=True)
        run_automated_pipeline()
    finally:
        colorama.deinit()
