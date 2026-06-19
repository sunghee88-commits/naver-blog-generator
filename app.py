import sys
import tempfile
import shutil
import zipfile
import io
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from content_generator import generate_blog_post, SUPPORTED_EXTS
from formatter import save_draft

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".m4v"}

st.set_page_config(
    page_title="네이버 블로그 초안 자동생성기",
    page_icon="✍️",
    layout="wide",
)

# ── 사이드바: API 키 ──────────────────────────────────────────
with st.sidebar:
    st.title("⚙️ 설정")
    api_key = st.text_input(
        "Google Gemini API 키",
        type="password",
        placeholder="AQ.Ab8RN...",
        help="aistudio.google.com/apikey 에서 발급",
    )
    st.markdown("---")
    st.caption("aistudio.google.com/apikey 에서 무료 발급")

# ── 메인 ────────────────────────────────────────────────────
st.title("✍️ 네이버 블로그 초안 자동생성기")
st.caption("사진·영상·장소 정보를 넣으면 SEO 최적화 초안을 자동으로 만들어드립니다.")

col1, col2 = st.columns([1, 1])

with col1:
    place = st.text_input("장소명 *", placeholder="예: 공덕동 야키도리 현")
    keywords_raw = st.text_input(
        "키워드 3개 * (쉼표로 구분)",
        placeholder="예: 공덕맛집, 야키도리맛집, 일식",
    )
    category = st.selectbox("카테고리", ["맛집", "카페", "여행", "숙박", "쇼핑", "기타"])
    address = st.text_input("주소 (선택)", placeholder="예: 서울 마포구 공덕동")

with col2:
    extra = st.text_area("추가 정보 (선택)", placeholder="예: 주차 가능, 혼밥 가능, 웨이팅 있음", height=100)
    photos = st.file_uploader(
        "사진 업로드 * (15장 이상 권장)",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
    )
    video = st.file_uploader(
        "영상 업로드 (선택, 15초 이상 권장)",
        type=["mp4", "mov", "avi", "m4v"],
        accept_multiple_files=False,
    )

# ── 유효성 검사 ───────────────────────────────────────────────
st.markdown("---")
ready = True

if not api_key:
    st.warning("왼쪽 사이드바에 Google API 키를 입력해주세요.")
    ready = False
if not place:
    st.warning("장소명을 입력해주세요.")
    ready = False

keywords = [k.strip() for k in keywords_raw.split(",") if k.strip()]
if len(keywords) < 3:
    st.warning("키워드를 쉼표로 구분해서 3개 이상 입력해주세요.")
    ready = False

if photos and len(photos) < 15:
    st.info(f"사진이 {len(photos)}장입니다. 네이버 기준 15장 이상 권장해요.")

# ── 생성 버튼 ─────────────────────────────────────────────────
generate = st.button("🚀 초안 생성하기", type="primary", disabled=not ready, use_container_width=True)

if generate:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        input_dir = tmp / "input"
        output_dir = tmp / "output"
        input_dir.mkdir()
        output_dir.mkdir()

        # 업로드된 사진 저장
        photo_paths = []
        for f in photos:
            dest = input_dir / f.name
            dest.write_bytes(f.read())
            photo_paths.append(dest)

        # 업로드된 영상 저장
        video_paths = []
        if video:
            dest = input_dir / video.name
            dest.write_bytes(video.read())
            video_paths.append(dest)

        with st.spinner("AI가 사진을 분석하고 초안을 작성 중입니다... (30초~1분 소요)"):
            try:
                post = generate_blog_post(
                    place_name=place,
                    keywords=keywords,
                    image_paths=photo_paths,
                    video_paths=video_paths,
                    category=category,
                    extra_info=extra,
                    address=address,
                    api_key=api_key,
                )
            except Exception as e:
                st.error(f"생성 실패: {e}")
                st.stop()

        paths = save_draft(post, output_dir, place, input_dir=input_dir)

        # ── 결과: SEO 체크 ────────────────────────────────────
        st.success("✅ 초안 생성 완료!")
        st.markdown("### 📊 네이버 SEO 요건 체크")

        char_count = post["char_count"]
        kw_counts = post.get("keyword_counts", {})
        photo_count = len(post.get("photo_order", []))
        has_video = post.get("has_video", False)
        has_map = post.get("has_map", False)
        tag_count = len(post.get("tags", []))

        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("글자수", f"{char_count:,}자", delta="✅ 충족" if char_count >= 1300 else "❌ 부족")
        c2.metric("사진", f"{photo_count}장", delta="✅ 충족" if photo_count >= 15 else "⚠️ 부족")
        c3.metric("영상", "포함 ✅" if has_video else "없음 ⚠️")
        c4.metric("네이버 지도", "포함 ✅" if has_map else "없음 ❌")
        c5.metric("태그", f"{tag_count}개", delta="✅ 충족" if tag_count >= 10 else "⚠️ 부족")

        if kw_counts:
            st.markdown("**키워드 반복 횟수** (기준: 3~5회)")
            kw_cols = st.columns(len(kw_counts))
            for col, (kw, cnt) in zip(kw_cols, kw_counts.items()):
                ok = 3 <= cnt <= 5
                col.metric(f"[{kw}]", f"{cnt}회", delta="✅" if ok else "⚠️ 조정 필요")

        # ── 결과: 미리보기 ────────────────────────────────────
        st.markdown("### 👀 미리보기")
        html_content = paths["html_path"].read_text(encoding="utf-8")
        st.components.v1.html(html_content, height=800, scrolling=True)

        # ── 결과: 다운로드 ────────────────────────────────────
        st.markdown("### 📥 파일 다운로드")

        # 전체 ZIP (초안 + 사진/영상 포함)
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in output_dir.rglob("*"):
                if f.is_file():
                    zf.write(f, f.relative_to(output_dir))
        zip_buf.seek(0)

        dl1, dl2, dl3 = st.columns(3)

        dl1.download_button(
            "📦 전체 다운로드 (ZIP)",
            data=zip_buf,
            file_name=f"{place}_blog.zip",
            mime="application/zip",
            use_container_width=True,
        )
        dl2.download_button(
            "📄 초안 텍스트",
            data=paths["text_path"].read_bytes(),
            file_name=paths["text_path"].name,
            mime="text/plain",
            use_container_width=True,
        )
        dl3.download_button(
            "🌐 미리보기 HTML",
            data=html_content.encode("utf-8"),
            file_name=paths["html_path"].name,
            mime="text/html",
            use_container_width=True,
        )

        st.markdown("---")
        st.markdown("""
**📋 다음 단계**
1. **전체 ZIP 다운로드** → 압축 풀기
2. `_draft.txt` 열어서 제목 / 본문 / 태그 복사 → 네이버 붙여넣기
3. `photos/` 폴더에서 번호 순서대로 사진 업로드
4. 🎬 영상 위치에 `photos/video_...` 파일 업로드
5. 🗺️ `draft.txt` 안의 지도 링크 클릭 → 에디터에서 [장소] 추가
6. 발행 버튼 직접 클릭 ✅
""")
