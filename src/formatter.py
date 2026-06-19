import re
import shutil
import base64
from datetime import datetime
from pathlib import Path
from urllib.parse import quote


def markdown_to_naver_text(body: str) -> str:
    lines = body.split("\n")
    result = []
    for line in lines:
        stripped = line.strip()
        if line.startswith("### "):
            result.extend(["", f"▶ {line[4:]}", ""])
        elif line.startswith("## "):
            result.extend(["", f"◆ {line[3:]}", ""])
        elif re.match(r"^\[사진\d+\]$", stripped):
            num = re.search(r"\d+", stripped).group()
            result.extend(["", f"📸 ↑ 사진 {num} 업로드 위치 (output/photos/{num.zfill(2)}_...)", ""])
        elif stripped == "[영상]":
            result.extend(["", "🎬 ↑ 영상 업로드 위치 (output/photos/ 영상 파일)", ""])
        elif stripped == "[지도]":
            result.extend(["", "🗺️  ↑ 여기에 네이버 지도 태그 삽입 (에디터 내 [장소] 버튼 사용)", ""])
        else:
            line = re.sub(r"\*\*(.*?)\*\*", r"\1", line)
            result.append(line)
    return "\n".join(result)


def markdown_to_html(body: str, photo_map: dict, video_map: dict, naver_map_url: str = "") -> str:
    lines = body.split("\n")
    result = []
    for line in lines:
        stripped = line.strip()
        if line.startswith("### "):
            result.append(f"<h3>{line[4:]}</h3>")
        elif line.startswith("## "):
            result.append(f"<h2>{line[3:]}</h2>")
        elif re.match(r"^\[사진\d+\]$", stripped):
            num = int(re.search(r"\d+", stripped).group())
            img_path = photo_map.get(num)
            if img_path:
                result.append(
                    f'<div class="media-slot">'
                    f'<img src="{img_path}" alt="사진 {num}">'
                    f'<p class="media-label">사진 {num}</p></div>'
                )
            else:
                result.append(f'<div class="media-slot empty">📸 사진 {num} 위치</div>')
        elif stripped == "[영상]":
            video_path = video_map.get(1)
            if video_path:
                result.append(
                    f'<div class="media-slot">'
                    f'<video controls style="max-width:100%;border-radius:8px;">'
                    f'<source src="{video_path}"></video>'
                    f'<p class="media-label">영상</p></div>'
                )
            else:
                result.append('<div class="media-slot empty">🎬 영상 업로드 위치</div>')
        elif stripped == "[지도]":
            result.append(
                '<div class="map-slot">'
                '<p>🗺️ <strong>네이버 지도 태그 삽입 위치</strong></p>'
                f'<p style="font-size:13px;color:#555;">① <a href="{naver_map_url}" target="_blank">지도 링크 열기</a> → ② 에디터 상단 [장소] 버튼 → ③ 장소명 검색 후 선택</p>'
                '</div>'
            )
        elif stripped == "":
            result.append("<br>")
        else:
            line = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", line)
            result.append(f"<p>{line}</p>")
    return "\n".join(result)


def copy_media_to_output(photo_order, video_order, input_dir, output_photos_dir) -> tuple[dict, dict, dict]:
    output_photos_dir.mkdir(exist_ok=True)
    photo_map = {}      # {번호: 파일경로} — 다운로드용
    photo_b64_map = {}  # {번호: base64 data URI} — HTML 미리보기용
    video_map = {}

    for i, filename in enumerate(photo_order, start=1):
        src = input_dir / filename
        if not src.exists():
            matches = list(input_dir.glob(f"*{Path(filename).suffix}"))
            src_candidates = [m for m in matches if m.name == filename]
            if not src_candidates:
                continue
            src = src_candidates[0]
        dst = output_photos_dir / f"{i:02d}_{filename}"
        shutil.copy2(src, dst)
        photo_map[i] = f"photos/{i:02d}_{filename}"

        # base64 인코딩 (HTML 미리보기 자체 포함용)
        ext = src.suffix.lower().lstrip(".")
        mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
        b64 = base64.b64encode(src.read_bytes()).decode()
        photo_b64_map[i] = f"data:{mime};base64,{b64}"

    for i, filename in enumerate(video_order or [], start=1):
        src = input_dir / filename
        if not src.exists():
            continue
        dst = output_photos_dir / f"video_{i:02d}_{filename}"
        shutil.copy2(src, dst)
        video_map[i] = f"photos/video_{i:02d}_{filename}"

    return photo_map, photo_b64_map, video_map


def save_draft(post: dict, output_dir: Path, place_name: str, input_dir: Path = None) -> dict:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = re.sub(r"[^\w가-힣]", "_", place_name)
    prefix = f"{timestamp}_{safe_name}"

    title = post.get("title", "")
    body = post.get("body", "")
    tags = post.get("tags", [])
    photo_order = post.get("photo_order", [])
    video_order = post.get("video_order", [])
    thumbnail = post.get("thumbnail", "")
    char_count = post.get("char_count", len(body))

    photo_map, photo_b64_map, video_map = {}, {}, {}
    if input_dir:
        photos_dir = output_dir / "photos"
        photo_map, photo_b64_map, video_map = copy_media_to_output(photo_order, video_order, input_dir, photos_dir)

    # 1. 텍스트 (붙여넣기용)
    naver_map_url = f"https://map.naver.com/v5/search/{quote(place_name)}"

    text_content = f"""■ 제목
{title}

{'='*60}

■ 본문
  📸 = 해당 번호 사진 업로드  🎬 = 영상 업로드  🗺️ = 아래 지도 링크 열고 [장소] 버튼으로 추가

{markdown_to_naver_text(body)}

{'='*60}

■ 태그
{', '.join(tags)}

{'='*60}

■ 🗺️ 네이버 지도 추가 방법 (30초)
  1. 아래 링크 클릭 → 장소 확인
     {naver_map_url}
  2. 네이버 블로그 에디터 상단 [장소] 버튼 클릭
  3. "{place_name}" 검색 → 선택

{'='*60}

■ 미디어 업로드 순서 (output/photos/ 폴더)
사진:
{''.join(f'  {i+1}. {p}' + chr(10) for i, p in enumerate(photo_order))}
영상:
{''.join(f'  {i+1}. {v}' + chr(10) for i, v in enumerate(video_order)) if video_order else '  없음'}

썸네일 추천: {thumbnail}
글자수: {char_count:,}자
"""

    text_path = output_dir / f"{prefix}_draft.txt"
    text_path.write_text(text_content, encoding="utf-8")

    # 2. HTML 미리보기
    tags_html = " ".join(f'<span class="tag">#{t}</span>' for t in tags)
    char_ok = char_count >= 1300
    photo_ok = len(photo_order) >= 15
    video_ok = post.get("has_video", False)
    map_ok = post.get("has_map", False)

    def check(ok): return "✅" if ok else "❌"

    html_content = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<title>블로그 초안 - {place_name}</title>
<style>
  body {{ font-family: "Apple SD Gothic Neo", "Noto Sans KR", sans-serif; max-width: 720px; margin: 40px auto; padding: 20px; color: #333; line-height: 1.9; }}
  .meta {{ background: #f8f9fa; border-left: 4px solid #03c75a; padding: 16px; margin-bottom: 20px; border-radius: 4px; font-size: 14px; }}
  .checklist {{ background: #fff; border: 1px solid #e0e0e0; border-radius: 8px; padding: 16px; margin-bottom: 24px; }}
  .checklist h3 {{ margin: 0 0 12px; font-size: 14px; color: #555; }}
  .check-item {{ display: flex; align-items: center; gap: 8px; padding: 4px 0; font-size: 14px; }}
  h1 {{ font-size: 22px; color: #1a1a1a; border-bottom: 2px solid #03c75a; padding-bottom: 10px; }}
  h2 {{ font-size: 19px; color: #03c75a; margin-top: 32px; }}
  h3 {{ font-size: 16px; color: #444; border-left: 3px solid #03c75a; padding-left: 10px; }}
  .media-slot {{ text-align: center; margin: 24px 0; }}
  .media-slot img, .media-slot video {{ max-width: 100%; border-radius: 8px; box-shadow: 0 2px 12px rgba(0,0,0,0.12); }}
  .media-label {{ font-size: 12px; color: #999; margin-top: 6px; }}
  .media-slot.empty {{ background: #f5f5f5; border: 2px dashed #ddd; padding: 30px; color: #bbb; border-radius: 8px; }}
  .map-slot {{ background: #e3f2fd; border-left: 4px solid #1976d2; padding: 16px; border-radius: 4px; margin: 20px 0; }}
  .tags {{ margin-top: 32px; padding-top: 16px; border-top: 1px solid #eee; }}
  .tag {{ display: inline-block; background: #e8f5e9; color: #2e7d32; padding: 4px 10px; border-radius: 20px; font-size: 13px; margin: 3px; }}
</style>
</head>
<body>

<div class="meta">
  <strong>네이버 블로그 초안 미리보기</strong> | {place_name} | {datetime.now().strftime('%Y-%m-%d %H:%M')}
</div>

<div class="checklist">
  <h3>■ 네이버 SEO 요건 체크</h3>
  <div class="check-item">{check(char_ok)} 글자수: {char_count:,}자 (기준 1,300자)</div>
  <div class="check-item">{check(photo_ok)} 사진: {len(photo_order)}장 (기준 15장)</div>
  <div class="check-item">{check(video_ok)} 영상: {'포함 ✓' if video_ok else '미포함 — 에디터에서 직접 추가'}</div>
  <div class="check-item">{check(map_ok)} 네이버 지도: {'위치 표시됨' if map_ok else '미포함'}</div>
  <div class="check-item">{'✅' if len(tags) >= 10 else '⚠️'} 태그: {len(tags)}개 (기준 10개)</div>
</div>

<h1>{title}</h1>

<div class="body-content">
{markdown_to_html(body, photo_b64_map, video_map, naver_map_url)}
</div>

<div class="tags">
<strong>태그:</strong><br>
{tags_html}
</div>

</body>
</html>"""

    html_path = output_dir / f"{prefix}_preview.html"
    html_path.write_text(html_content, encoding="utf-8")

    return {"text_path": text_path, "html_path": html_path}
