"""
네이버 블로그 초안 자동생성 CLI

사용법:
  python main.py --place "장소명" --keywords "키워드1,키워드2,키워드3"
  python main.py --place "공덕동 야키도리 현" --keywords "공덕맛집,야키도리맛집,일식" --category 일식
  python main.py  # 대화형 입력
"""

import sys
import argparse
import subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config import GOOGLE_API_KEY as API_KEY, INPUT_DIR, OUTPUT_DIR
from content_generator import generate_blog_post, SUPPORTED_EXTS
from formatter import save_draft

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".m4v"}


def get_media_from_input():
    photos = sorted([p for p in INPUT_DIR.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS])
    videos = sorted([p for p in INPUT_DIR.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS])
    return photos, videos


def interactive_input() -> dict:
    print("\n네이버 블로그 초안 자동생성기")
    print("=" * 40)
    place = input("장소명: ").strip()
    kw_raw = input("키워드 3개 (쉼표로 구분): ").strip()
    keywords = [k.strip() for k in kw_raw.split(",") if k.strip()]
    category = input("카테고리 (맛집/카페/여행 등, 기본값: 맛집): ").strip() or "맛집"
    extra = input("추가 정보 (선택, 엔터 건너뜀): ").strip()
    return {"place": place, "keywords": keywords, "category": category, "extra": extra}


def parse_args():
    parser = argparse.ArgumentParser(description="네이버 블로그 초안 자동생성")
    parser.add_argument("--place", help="장소명")
    parser.add_argument("--keywords", help="키워드 (쉼표 구분, 3개 이상)")
    parser.add_argument("--category", default="맛집", help="카테고리 (기본값: 맛집)")
    parser.add_argument("--extra", default="", help="추가 정보")
    parser.add_argument("--address", default="", help="장소 주소 (네이버 지도 검색용)")
    return parser.parse_args()


def main():
    if not API_KEY:
        print("❌ GOOGLE_API_KEY가 설정되지 않았습니다.")
        sys.exit(1)

    args = parse_args()

    if args.place and args.keywords:
        params = {
            "place": args.place,
            "keywords": [k.strip() for k in args.keywords.split(",")],
            "category": args.category,
            "extra": args.extra,
            "address": args.address,
        }
    else:
        params = interactive_input()
        params["address"] = input("장소 주소 (선택, 네이버지도 검색용): ").strip()

    photos, videos = get_media_from_input()

    print(f"\n📁 사진: {len(photos)}장  |  영상: {len(videos)}개")
    if len(photos) < 15:
        print(f"  ⚠️  네이버 기준 15장 이상 권장 (현재 {len(photos)}장)")

    print(f"\n✍️  초안 생성 중... ({params['place']} / {params['keywords']})")

    try:
        post = generate_blog_post(
            place_name=params["place"],
            keywords=params["keywords"],
            image_paths=photos,
            video_paths=videos,
            category=params["category"],
            extra_info=params["extra"],
            address=params.get("address", ""),
        )
    except Exception as e:
        print(f"❌ 생성 실패: {e}")
        sys.exit(1)

    paths = save_draft(post, OUTPUT_DIR, params["place"], input_dir=INPUT_DIR)

    # 검증 결과 출력
    char_count = post["char_count"]
    kw_counts = post.get("keyword_counts", {})
    photo_count = len(post.get("photo_order", []))
    has_video = post.get("has_video", False)
    has_map = post.get("has_map", False)

    print("\n✅ 초안 생성 완료!")
    print(f"\n■ 네이버 SEO 요건 체크")
    print(f"  {'✅' if char_count >= 1300 else '❌'} 글자수: {char_count:,}자 (기준 1,300자)")
    print(f"  {'✅' if photo_count >= 15 else '⚠️ '} 사진: {photo_count}장 (기준 15장)")
    print(f"  {'✅' if has_video else '⚠️ '} 영상: {'포함' if has_video else '없음'}")
    print(f"  {'✅' if has_map else '❌'} 네이버 지도: {'포함' if has_map else '미포함'}")
    print(f"  {'✅' if len(post.get('tags', [])) >= 10 else '⚠️ '} 태그: {len(post.get('tags', []))}개 (기준 10개)")
    if kw_counts:
        print(f"  키워드 반복 횟수:")
        for kw, cnt in kw_counts.items():
            ok = 3 <= cnt <= 5
            print(f"    {'✅' if ok else '⚠️ '} [{kw}]: {cnt}회 (기준 3~5회)")

    print(f"\n📄 생성된 파일:")
    print(f"   붙여넣기용:  {paths['text_path']}")
    print(f"   미리보기:    {paths['html_path']}")
    print(f"   사진/영상:   {OUTPUT_DIR}/photos/")

    subprocess.run(["open", str(paths["html_path"])], check=False)

    print("\n📋 다음 단계:")
    print("  1. 미리보기 확인 후 제목/본문/태그 복사 → 네이버 붙여넣기")
    print("  2. 📸 위치마다 output/photos/ 번호순 사진 업로드")
    print("  3. 🎬 영상 위치에 output/photos/ 영상 업로드")
    print("  4. 🗺️  [지도] 위치에 네이버 지도 태그 추가 (필수!)")
    print("  5. 발행 버튼 직접 클릭 ✅")


if __name__ == "__main__":
    main()
