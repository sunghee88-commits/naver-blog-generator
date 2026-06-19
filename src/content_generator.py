import json
from pathlib import Path
from google import genai
from PIL import Image
from config import GOOGLE_API_KEY, MIN_CHARS, KEYWORD_REPEAT_MIN, KEYWORD_REPEAT_MAX, KEYWORDS_IN_TITLE

SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}

def load_images(image_paths: list[Path]) -> list:
    images = []
    for path in image_paths:
        if path.suffix.lower() not in SUPPORTED_EXTS:
            continue
        images.append(Image.open(path))
    return images


def count_keywords(body: str, keywords: list[str]) -> dict:
    result = {}
    for kw in keywords:
        result[kw] = body.count(kw)
    return result


def generate_blog_post(
    place_name: str,
    keywords: list[str],
    image_paths: list[Path],
    video_paths: list[Path] = None,
    category: str = "맛집",
    extra_info: str = "",
    address: str = "",
    api_key: str = None,
) -> dict:
    if len(keywords) < KEYWORDS_IN_TITLE:
        raise ValueError(f"키워드를 {KEYWORDS_IN_TITLE}개 이상 입력해주세요.")

    client = genai.Client(api_key=api_key or GOOGLE_API_KEY)
    video_paths = video_paths or []
    kw_str = ", ".join(f"[{k}]" for k in keywords)
    images = load_images(image_paths[:16])

    photo_names = [p.name for p in image_paths]
    video_names = [v.name for v in video_paths]
    photo_list_str = "\n".join(f"{i+1}. {n}" for i, n in enumerate(photo_names))
    video_list_str = "\n".join(f"{i+1}. {n}" for i, n in enumerate(video_names)) if video_names else "없음"

    prompt = f"""당신은 네이버 블로그 SEO 전문가입니다.
주어진 사진과 정보를 바탕으로 네이버 상위 노출에 최적화된 블로그 포스팅 초안을 작성합니다.

## 반드시 지켜야 할 규칙

### 제목 (3-5-1 법칙)
- 키워드 {KEYWORDS_IN_TITLE}개를 모두 자연스럽게 포함
- 클릭하고 싶은 매력적인 제목

### 본문 (3-5-1 법칙)
- 최소 {MIN_CHARS}자 이상
- 핵심 키워드 각각 {KEYWORD_REPEAT_MIN}~{KEYWORD_REPEAT_MAX}회 자연스럽게 반복 (너무 억지스럽지 않게)
- 소제목(###)으로 단락 구분 5개 이상
- 개인 경험담 위주: 방문 동기 → 분위기/인테리어 → 메뉴/서비스 → 맛/경험 → 총평

### 사진 삽입 규칙
- [사진N] 마커는 텍스트 문단과 문단 사이에 1장씩만 배치
- [사진N] 앞뒤에 반드시 2줄 이상의 텍스트 필요
- [사진N]을 연속으로 2개 이상 나란히 쓰는 것 절대 금지
- 전체 사진을 본문 전체에 고르게 분산 (전체 {len(photo_names)}장 모두 사용)

### 영상 삽입 규칙
{"- [영상] 마커를 본문 중간 (분위기나 음식 설명 단락 뒤)에 1회 삽입" if video_names else "- 영상 없음"}

### 네이버 지도 삽입 규칙 (필수!)
- [지도] 마커를 본문 도입부(첫 소제목 근처)에 반드시 1회 삽입
- [지도] 앞에 장소명과 주소 언급

### 태그
- 10~15개 해시태그 (장소명, 지역명, 카테고리, 키워드 포함)

## 포스팅 정보
- **장소명**: {place_name}
- **카테고리**: {category}
- **주소**: {address if address else "작성자가 별도 추가 예정"}
- **핵심 키워드**: {kw_str}
- **추가 정보**: {extra_info if extra_info else "없음"}

## 미디어 목록
사진 ({len(photo_names)}장):
{photo_list_str}

영상 ({len(video_names)}개):
{video_list_str}

## 출력 형식 (JSON만 출력, 다른 설명 없이)
{{
  "title": "제목",
  "body": "본문 (마크다운, 소제목은 ###, [사진N]/[영상]/[지도] 마커 포함)",
  "tags": ["태그1", ...],
  "photo_order": ["파일명1.jpg", ...],
  "video_order": ["파일명1.mp4", ...],
  "thumbnail": "첫번째사진.jpg"
}}"""

    contents = [prompt] + images

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=contents,
    )

    raw = response.text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.rsplit("```", 1)[0]

    result = json.loads(raw)
    body = result.get("body", "")
    result["char_count"] = len(body)
    result["keyword_counts"] = count_keywords(body, keywords)
    result["has_video"] = "[영상]" in body
    result["has_map"] = "[지도]" in body
    return result
