import re
import requests
import time
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from tqdm import tqdm  # 用于显示进度条


def count_words_from_url(url: str, session: requests.Session, exclude_inline_code: bool = True) -> int:
    """
    从单个 URL 抓取并统计单词数，排除代码部分。
    使用 requests.Session 来复用连接。
    """
    try:
        # 使用传入的 session 发起请求，并设置合理的超时
        resp = session.get(url, timeout=30)
        resp.raise_for_status()  # 如果请求失败（如 404），会抛出异常

        soup = BeautifulSoup(resp.text, "lxml")

        # 1) 移除导航、页眉页脚等非正文区域
        non_content_selectors = [
            "nav", "#header", "#footer", ".menu", "div#toc", "div.toc"
        ]
        for sel in non_content_selectors:
            for node in soup.select(sel):
                node.decompose()

        # 2) 移除块级代码
        block_code_selectors = [
            "pre", "div.example", "div.smallexample", "div.verbatim", "div[class*=example]"
        ]
        for sel in block_code_selectors:
            for node in soup.select(sel):
                node.decompose()

        # 3) 移除行内代码（根据需求，这次我们设为默认开启）
        if exclude_inline_code:
            inline_code_selectors = ["code", "samp", "kbd", "var"]
            for sel in inline_code_selectors:
                for node in soup.select(sel):
                    node.decompose()

        # 4) 提取正文文本
        main_content = soup.select_one("#content") or soup.select_one("div#document") or soup.body
        text = main_content.get_text(separator=" ") if main_content else ""

        # 5) 文本清洗与单词统计
        text = re.sub(r"\s+", " ", text).strip()
        words = re.findall(r"[A-Za-z0-9']+", text)

        return len(words)

    except requests.RequestException as e:
        print(f"\n[!] Error fetching {url}: {e}")
        return 0
    except Exception as e:
        print(f"\n[!] Error processing {url}: {e}")
        return 0


def crawl_and_count_full_document(start_url: str):
    """
    从起始 URL 开始，爬取目录下的所有页面并统计总单词数。
    """
    base_path = urlparse(start_url).path.rsplit('/', 1)[0]

    # 设置请求头并创建会话
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/120.0.0.0 Safari/537.36"
    }
    session = requests.Session()
    session.headers.update(headers)

    # --- 1. 发现所有需要爬取的链接 ---
    print(f"[*] Discovering all chapter links from: {start_url}")
    try:
        main_page_resp = session.get(start_url, timeout=30)
        main_page_resp.raise_for_status()

        soup = BeautifulSoup(main_page_resp.text, "lxml")

        # 查找目录区域内的所有链接
        toc = soup.select_one("div.toc") or soup.select_one("div#toc")
        if not toc:
            print("[!] Could not find the table of contents. Aborting.")
            return

        links_to_crawl = set()
        for a_tag in toc.find_all("a", href=True):
            href = a_tag['href']
            # 将相对 URL 转换为绝对 URL
            full_url = urljoin(start_url, href)
            # 确保链接是文档内部的，并去除#片段标识符
            if full_url.startswith(start_url.rsplit('/', 1)[0]):
                links_to_crawl.add(full_url.split('#')[0])

        # 把首页也加入统计列表
        links_to_crawl.add(start_url)

        sorted_links = sorted(list(links_to_crawl))
        print(f"[*] Found {len(sorted_links)} unique pages to process.")

    except requests.RequestException as e:
        print(f"[!] Failed to fetch the main table of contents: {e}")
        return

    # --- 2. 遍历链接并统计 ---
    total_word_count = 0

    # 使用 tqdm 创建进度条
    with tqdm(total=len(sorted_links), desc="Processing pages", unit="page") as pbar:
        for url in sorted_links:
            count = count_words_from_url(url, session)
            total_word_count += count

            pbar.set_postfix_str(f"Words: {count}, Total: {total_word_count}")
            pbar.update(1)

            # 礼貌性延迟，避免对服务器造成过大压力
            time.sleep(0.1)

    print("\n" + "=" * 40)
    print("      GCC Full Document Word Count Results")
    print("=" * 40)
    print(f"Total pages processed: {len(sorted_links)}")
    print(f"Total word count (code excluded): {total_word_count}")
    print("=" * 40)


if __name__ == "__main__":
    gcc_docs_url = "https://gcc.gnu.org/onlinedocs/gcc-15.2.0/gcc/"
    crawl_and_count_full_document(gcc_docs_url)

