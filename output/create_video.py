#!/usr/bin/env python3
"""
Art-Bakery Collab - Japanese Shorts Video Generator
사진 4장 + 일본어 TTS → YouTube Shorts (9:16)
"""

import subprocess
import os
import sys
import glob
from pathlib import Path

# ── 설정 ─────────────────────────────────────────────────────────────────────

AUDIO_PATH   = "/home/user/speedpack/output/narration_ja.mp3"
PHOTOS_DIR   = "/home/user/speedpack/photos"
OUTPUT_PATH  = "/home/user/speedpack/output/artbakery_shorts.mp4"
FONT_PATH    = "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf"
TMP_DIR      = "/tmp/artbakery"

# 일본어 자막 텍스트
SCRIPT = "アートと焼き立てパンの夢のコラボ。見た目も美しく味も格別。職人の逸品をぜひお試しください！"

# ── 유틸리티 ─────────────────────────────────────────────────────────────────

def run(cmd, **kw):
    result = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if result.returncode != 0:
        print(f"ERROR: {' '.join(cmd[:3])}")
        print(result.stderr[-1500:])
        sys.exit(1)
    return result

def get_duration(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True
    )
    return float(r.stdout.strip())

def get_photos():
    exts = ["*.jpg", "*.jpeg", "*.png", "*.JPG", "*.JPEG", "*.PNG"]
    photos = []
    for ext in exts:
        photos.extend(glob.glob(os.path.join(PHOTOS_DIR, ext)))
    # 테스트 파일 제외 (실제 사진만)
    photos = [p for p in sorted(photos) if "test_photo" not in Path(p).name]
    if not photos:
        # 테스트 모드: test_photo 포함
        photos = sorted(glob.glob(os.path.join(PHOTOS_DIR, "*.jpg")))
    return photos

# ── 핵심 로직 ─────────────────────────────────────────────────────────────────

def resize_photos(photos):
    """각 사진을 9:16(1080x1920)으로 크롭/스케일"""
    os.makedirs(TMP_DIR, exist_ok=True)
    resized = []
    for i, photo in enumerate(photos):
        out = f"{TMP_DIR}/photo_{i:02d}.jpg"
        run([
            "ffmpeg", "-y", "-i", photo,
            "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
            "-q:v", "2", out
        ])
        resized.append(out)
        print(f"   크롭 완료: {Path(photo).name}")
    return resized

def create_photo_clips(resized_photos, seg_duration):
    """각 사진을 지정 시간의 클립으로 변환"""
    clips = []
    for i, photo in enumerate(resized_photos):
        out = f"{TMP_DIR}/clip_{i:02d}.mp4"
        # 켄번즈 효과: 살짝 줌인
        zoom_speed = 0.0003
        run([
            "ffmpeg", "-y", "-loop", "1", "-i", photo,
            "-vf", (
                f"zoompan=z='min(zoom+{zoom_speed},1.1)':d={int(seg_duration*30)}:"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920,"
                f"fps=30"
            ),
            "-t", str(seg_duration),
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            out
        ])
        clips.append(out)
        print(f"   클립 생성: clip_{i:02d}.mp4 ({seg_duration:.1f}s)")
    return clips

def concat_clips(clips):
    """클립들을 이어붙이기"""
    list_file = f"{TMP_DIR}/clips.txt"
    with open(list_file, "w") as f:
        for clip in clips:
            f.write(f"file '{clip}'\n")
    out = f"{TMP_DIR}/combined.mp4"
    run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", list_file,
        "-c", "copy", out
    ])
    return out

def add_audio_and_subtitles(video_path, audio_path, output_path):
    """오디오 + 자막 합성"""
    # 자막을 화면 하단에 그라데이션 박스와 함께 표시
    subtitle_filter = (
        f"drawtext="
        f"fontfile={FONT_PATH}:"
        f"text='{SCRIPT}':"
        f"fontcolor=white:"
        f"fontsize=44:"
        f"borderw=4:"
        f"bordercolor=black@0.8:"
        f"x=(w-text_w)/2:"
        f"y=h-text_h-100:"
        f"enable='between(t,0,30)'"
    )

    run([
        "ffmpeg", "-y",
        "-i", video_path,
        "-i", audio_path,
        "-vf", subtitle_filter,
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest",
        "-movflags", "+faststart",
        output_path
    ])

def main():
    print("=" * 55)
    print("  아트베이커리 일본어 Shorts 영상 생성기")
    print("=" * 55)

    # 1. 사진 확인
    photos = get_photos()
    if not photos:
        print(f"\n❌ {PHOTOS_DIR} 에 사진이 없습니다.")
        print("   사진을 업로드 후 다시 실행:")
        print(f"   python3 {Path(__file__).name}")
        sys.exit(1)

    print(f"\n✅ 사진 {len(photos)}장:")
    for p in photos:
        print(f"   - {Path(p).name}")

    if not os.path.exists(AUDIO_PATH):
        print(f"\n❌ 오디오 없음: {AUDIO_PATH}")
        sys.exit(1)

    duration = get_duration(AUDIO_PATH)
    seg = duration / len(photos)
    print(f"\n✅ 오디오: {Path(AUDIO_PATH).name} ({duration:.1f}초)")
    print(f"   → 사진 1장당 {seg:.1f}초")

    # 2. 사진 크롭
    print("\n[1/4] 사진 9:16 크롭 중...")
    resized = resize_photos(photos)

    # 3. 클립 생성 (켄번즈 줌 효과)
    print("\n[2/4] 클립 생성 중 (켄번즈 효과)...")
    clips = create_photo_clips(resized, seg)

    # 4. 클립 연결
    print("\n[3/4] 클립 연결 중...")
    combined = concat_clips(clips)

    # 5. 오디오 + 자막 합성
    print("\n[4/4] 오디오 + 자막 합성 중...")
    add_audio_and_subtitles(combined, AUDIO_PATH, OUTPUT_PATH)

    # 결과 확인
    if os.path.exists(OUTPUT_PATH):
        size_mb = os.path.getsize(OUTPUT_PATH) / (1024 * 1024)
        final_duration = get_duration(OUTPUT_PATH)
        print(f"\n{'='*55}")
        print(f"✅ 완성: {OUTPUT_PATH}")
        print(f"   크기: {size_mb:.1f}MB  |  길이: {final_duration:.1f}초")
        print(f"   포맷: 1080×1920 (YouTube Shorts)")
        print(f"{'='*55}")
    else:
        print("❌ 영상 생성 실패")
        sys.exit(1)

if __name__ == "__main__":
    main()
