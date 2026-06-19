import sys
import tempfile
import zipfile
import io
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from content_generator import generate_blog_post, SUPPORTED_EXTS, TONE_PROMPTS
from formatter import save_draft

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".m4v"}

st.set_page_config(
    page_title="네이버 블로그 자동생성기",
    page_icon="✍️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
  /* 전체 배경 */
  .stApp { background-color: #f7f8fa; }

  /* 사이드바 */
  [data-testid="stSidebar"] { background-color: #03c75a; }
  [data-testid="stSidebar"] * { color: white !important; }
  [data-testid="stSidebar"] input { color: #333 !important; background: white !important; border-radius: 8px; }
  [data-testid="stSidebar"] label { color: white !important; font-weight: 600; }

  /* 헤더 */
  .main-header {
    background: linear-gradient(135deg, #03c75a, #00a847);
    color: white;
    padding: 32px;
    border-radius: 16px;
    margin-bottom: 28px;
    text-align: center;
  }
  .main-header h1 { font-size: 28px; margin: 0 0 6px; font-weight: 800; }
  .main-header p { margin: 0; opacity: 0.9; font-size: 15px; }

  /* 카드 */
  .card {
    background: white;
    border-radius: 16px;
    padding: 24px;
    box-shadow: 0 2px 12px rgba(0,0,0,0.06);
    margin-bottom: 20px;
  }
  .card-title {
    font-size: 15px;
    font-weight: 700;
    color: #03c75a;
    margin-bottom: 16px;
    padding-bottom: 10px;
    border-bottom: 2px solid #e8f5e9;
  }

  /* 버튼 */
  .stButton > button {
    background: linear-gradient(135deg, #03c75a, #00a847) !important;
    color: white !important;
    border: none !important;
    border-radius: 12px !important;
    font-size: 16px !important;
    font-weight: 700 !important;
    padding: 14px !important;
    width: 100%;
    box-shadow: 0 4px 16px rgba(3,199,90,0.3) !important;
    transition: all 0.2s !important;
  }
  .stButton > button:hover { transform: translateY(-2px) !important; }

  /* SEO 체크 배지 */
  .seo-badge {
    display: inline-flex; align-items: center; gap: 6px;
    background: #e8f5e9; color: #2e7d32;
    padding: 8px 16px; border-radius: 20px;
    font-size: 14px; font-weight: 600; margin: 4px;
  }
  .seo-badge.fail { background: #fce4ec; color: #c62828; }
  .seo-badge.warn { background: #fff8e1; color: #f57f17; }

  /* 다운로드 버튼 */
  .stDownloadButton > button {
    border-radius: 10px !important;
    font-weight: 600 !important;
  }

  /* 인풋 스타일 */
  .stTextInput input, .stTextArea textarea, .stSelectbox select {
    border-radius: 10px !important;
    border: 1.5px solid #e0e0e0 !important;
  }
  .stTextInput input:focus, .stTextArea textarea:focus {
    border-color: #03c75a !important;
    box-shadow: 0 0 0 2px rgba(3,199,90,0.15) !important;
  }
</style>
""", unsafe_allow_html=True)

# ── 사이드바 ──────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚙️ 설정")
    st.markdown("---")
    api_key = st.text_input(
        "Google Gemini API 키",
        type="password",
        placeholder="AQ.Ab8RN...",
    )
    st.caption("🔗 [무료 발급 받기](https://aistudio.google.com/apikey)")
    st.markdown("---")
    st.markdown("**사용 방법**")
    st.markdown("""
1. API 키 입력
2. 장소 정보 & 사진 업로드
3. 생성 버튼 클릭
4. 결과 다운로드 후 네이버 붙여넣기
""")

# ── 헤더 ────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
  <h1>✍️ 네이버 블로그 자동생성기</h1>
  <p>사진과 정보를 넣으면 SEO 최적화 블로그 초안을 자동으로 만들어드립니다</p>
</div>
""", unsafe_allow_html=True)

# ── 입력 폼 ────────────────────────────────────────────────
col_left, col_right = st.columns([1, 1], gap="large")

with col_left:
    st.markdown('<div class="card"><div class="card-title">📍 장소 정보</div>', unsafe_allow_html=True)
    place = st.text_input("장소명 *", placeholder="예: 공덕동 야키도리 현")
    keywords_raw = st.text_input("키워드 3개 * (쉼표로 구분)", placeholder="예: 공덕맛집, 야키도리맛집, 일식")
    col_a, col_b = st.columns(2)
    with col_a:
        category = st.selectbox("카테고리", ["맛집", "카페", "여행", "숙박", "쇼핑", "기타"])
    with col_b:
        tone = st.selectbox("글 스타일", list(TONE_PROMPTS.keys()))
    address = st.text_input("주소 (선택)", placeholder="예: 서울 마포구 공덕동")
    extra = st.text_area("추가 정보 (선택)", placeholder="예: 주차 가능, 혼밥 가능, 웨이팅 있음", height=80)
    st.markdown('</div>', unsafe_allow_html=True)

with col_right:
    st.markdown('<div class="card"><div class="card-title">📸 미디어 업로드</div>', unsafe_allow_html=True)
    photos = st.file_uploader(
        "사진 업로드 (15장 이상 권장)",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
        help="네이버 기준 15장 이상 권장"
    )
    if photos:
        status = "✅" if len(photos) >= 15 else "⚠️"
        st.caption(f"{status} {len(photos)}장 선택됨 (기준: 15장 이상)")

    video = st.file_uploader(
        "영상 업로드 (15초 이상 권장)",
        type=["mp4", "mov", "avi", "m4v"],
    )
    if video:
        st.caption("✅ 영상 1개 선택됨")
    st.markdown('</div>', unsafe_allow_html=True)

# ── 생성 버튼 ────────────────────────────────────────────────
keywords = [k.strip() for k in keywords_raw.split(",") if k.strip()]

errors = []
if not api_key: errors.append("왼쪽 사이드바에 API 키를 입력해주세요")
if not place: errors.append("장소명을 입력해주세요")
if len(keywords) < 3: errors.append("키워드를 3개 이상 입력해주세요")

for err in errors:
    st.warning(f"⚠️ {err}")

st.markdown("<br>", unsafe_allow_html=True)
generate = st.button("🚀 블로그 초안 생성하기", disabled=bool(errors), use_container_width=True)

# ── 생성 실행 ────────────────────────────────────────────────
if generate:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        input_dir = tmp / "input"
        output_dir = tmp / "output"
        input_dir.mkdir()
        output_dir.mkdir()

        photo_paths = []
        for f in (photos or []):
            dest = input_dir / f.name
            dest.write_bytes(f.read())
            photo_paths.append(dest)

        video_paths = []
        if video:
            dest = input_dir / video.name
            dest.write_bytes(video.read())
            video_paths.append(dest)

        with st.spinner("📝 AI가 사진을 분석하고 초안을 작성 중... (30초~1분)"):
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
                    tone=tone,
                )
            except Exception as e:
                st.error(f"❌ 생성 실패: {e}")
                st.stop()

        paths = save_draft(post, output_dir, place, input_dir=input_dir)

        # ── 결과 헤더 ─────────────────────────────────────────
        st.markdown("---")
        st.markdown("## ✅ 초안 생성 완료!")

        # SEO 체크
        char_count = post["char_count"]
        kw_counts = post.get("keyword_counts", {})
        photo_count = len(post.get("photo_order", []))
        has_video = post.get("has_video", False)
        has_map = post.get("has_map", False)
        tag_count = len(post.get("tags", []))

        def badge(ok, warn=False):
            cls = "seo-badge" if ok else ("seo-badge warn" if warn else "seo-badge fail")
            return cls

        badges_html = f"""
<div style="margin:16px 0;">
  <span class="{badge(char_count>=1300)}">{'✅' if char_count>=1300 else '❌'} 글자수 {char_count:,}자</span>
  <span class="{badge(photo_count>=15, photo_count>0)}">{'✅' if photo_count>=15 else '⚠️'} 사진 {photo_count}장</span>
  <span class="{badge(has_video, True)}">{'✅' if has_video else '⚠️'} 영상</span>
  <span class="{badge(has_map)}">{'✅' if has_map else '❌'} 지도</span>
  <span class="{badge(tag_count>=10)}">{'✅' if tag_count>=10 else '⚠️'} 태그 {tag_count}개</span>
  {''.join(f'<span class="{badge(3<=cnt<=5, True)}">{"✅" if 3<=cnt<=5 else "⚠️"} [{kw}] {cnt}회</span>' for kw, cnt in kw_counts.items())}
</div>
"""
        st.markdown(badges_html, unsafe_allow_html=True)

        # ── 미리보기 ──────────────────────────────────────────
        st.markdown("### 👀 미리보기")
        html_content = paths["html_path"].read_text(encoding="utf-8")
        st.components.v1.html(html_content, height=900, scrolling=True)

        # ── 다운로드 ──────────────────────────────────────────
        st.markdown("### 📥 다운로드")

        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in output_dir.rglob("*"):
                if f.is_file():
                    zf.write(f, f.relative_to(output_dir))
        zip_buf.seek(0)

        dl1, dl2, dl3 = st.columns(3)
        dl1.download_button("📦 전체 ZIP", data=zip_buf, file_name=f"{place}_blog.zip", mime="application/zip", use_container_width=True)
        dl2.download_button("📄 초안 텍스트", data=paths["text_path"].read_bytes(), file_name=paths["text_path"].name, mime="text/plain", use_container_width=True)
        dl3.download_button("🌐 미리보기 HTML", data=html_content.encode("utf-8"), file_name=paths["html_path"].name, mime="text/html", use_container_width=True)

        st.info("""
**📋 다음 단계**
1. 전체 ZIP 다운로드 후 압축 풀기
2. `_draft.txt` 열어서 제목 / 본문 / 태그 복사 → 네이버 붙여넣기
3. `photos/` 폴더에서 번호 순서대로 사진 업로드
4. 🗺️ draft.txt 안의 지도 링크 클릭 → 에디터에서 [장소] 추가
5. 발행 버튼 직접 클릭 ✅
""")
