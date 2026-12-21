"""Idempotently add an article card to the named latest-article components.

This deliberately targets component-specific markers instead of replacing the
first generic <ol> on a page (which may be the article table of contents).
"""
from pathlib import Path
import re

ROOT = Path(__file__).parent
SLUG = "/no-hu-pg"
CARD = '''<a class="blog-carousel-card" href="/no-hu-pg"><span class="blog-carousel-image"><img src="assets/no-hu-pg-pg-soft-brand-roles.webp" width="800" height="400" alt="Nổ Hũ PG và nhà phát triển PG Soft" title="Nổ Hũ PG: Đặc Điểm Và Cách Đọc Luật, Bảng Thưởng Từng Game" loading="lazy"><time datetime="2026-12-21">21/12/2026</time></span><span class="blog-carousel-card-copy"><strong>Nổ Hũ PG: Đặc Điểm Và Cách Đọc Luật, Bảng Thưởng Từng Game</strong><i aria-hidden="true"></i><span>Tìm hiểu biểu tượng, bảng trả thưởng, mức cược và RTP của từng game PG.</span></span></a>'''
LATEST = '''<li><a class="blog-latest-card" href="/no-hu-pg"><img src="assets/no-hu-pg-pg-soft-brand-roles.webp" width="800" height="400" alt="Nổ Hũ PG và nhà phát triển PG Soft" title="Nổ Hũ PG: Đặc Điểm Và Cách Đọc Luật, Bảng Thưởng Từng Game" loading="lazy"><span class="blog-latest-copy"><span class="blog-latest-name">Nổ Hũ PG: Đặc Điểm Và Cách Đọc Luật, Bảng Thưởng Từng Game</span><time datetime="2026-12-21">21/12/2026</time></span></a></li>'''


def insert_once(html: str, marker: str, fragment: str, component: str) -> str:
    start = html.find(marker)
    if start < 0:
        return html
    # Scope duplicate detection and insertion to the component body only.
    if component == "carousel":
        end = html.find('</div></section>', start)
        close = '<div class="blog-carousel-track" tabindex="0" aria-label="Bài viết mới nhất">'
    else:
        end = html.find('</ol>', start)
        close = '<h2 id="blog-latest-title">BÀI VIẾT MỚI</h2><ol>'
    if end < 0:
        raise ValueError(f"Unclosed {component} component")
    section = html[start:end]
    if f'href="{SLUG}"' in section:
        return html
    if html.count(close) != 1:
        raise ValueError(f"Expected exactly one {component} insertion point")
    return html.replace(close, close + fragment, 1)


for page in ROOT.glob('*.html'):
    html = page.read_text(encoding='utf-8')
    updated = insert_once(html, 'class="blog-carousel-track"', CARD, 'carousel')
    updated = insert_once(updated, '<h2 id="blog-latest-title">BÀI VIẾT MỚI</h2>', LATEST, 'latest')
    if updated != html:
        page.write_text(updated, encoding='utf-8')
