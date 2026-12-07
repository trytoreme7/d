#!/usr/bin/env python3
"""사진 톤 일괄 맞춤 (기준 사진 또는 프리셋 기준).

사용 예:
  # 1) 기준 사진(1장 이상)으로 톤 프로필 만들기
  python tone_match.py profile ref1.jpg ref2.jpg -o my_tone.json

  # 2) 프로필(또는 프리셋)로 폴더 전체 보정
  python tone_match.py apply photos/ -o out/ --tone my_tone.json
  python tone_match.py apply photos/ -o out/ --tone airbnb_bright --strength 0.8

  # 3) 프리셋 목록
  python tone_match.py presets
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps

PCTS = [1, 5, 25, 50, 75, 95, 99]          # 밝기 분포 기준점(백분위)
EXTS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}
try:                                         # 아이폰 HEIC 지원 (pip install pillow-heif)
    import pillow_heif; pillow_heif.register_heif_opener(); EXTS |= {".heic", ".heif"}
except ImportError:
    pass

# 프리셋: L 백분위(0~100), a/b 평균(+a 붉음, +b 노랑=따뜻함), 채도 표준편차
PRESETS = {
    "airbnb_bright": {"desc": "밝고 화사, 살짝 따뜻 (숙소 대표사진용)",
        "L": [8, 22, 55, 72, 84, 95, 98], "a": 1.5, "b": 6.0, "chroma": 14.0},
    "clean_white":   {"desc": "화이트·미니멀, 중립 색온도",
        "L": [10, 25, 60, 76, 87, 96, 99], "a": 0.5, "b": 2.0, "chroma": 10.0},
    "warm_cozy":     {"desc": "아늑한 저녁 조명 느낌, 따뜻하게",
        "L": [5, 15, 42, 60, 74, 90, 96], "a": 3.0, "b": 12.0, "chroma": 16.0},
    "natural":       {"desc": "자연스러운 보정, 과하지 않게",
        "L": [5, 16, 45, 62, 76, 91, 97], "a": 1.0, "b": 4.0, "chroma": 13.0},
}

# ---------- sRGB <-> CIELAB (D65) ----------
_M = np.array([[0.4124564, 0.3575761, 0.1804375],
               [0.2126729, 0.7151522, 0.0721750],
               [0.0193339, 0.1191920, 0.9503041]])
_Mi = np.linalg.inv(_M)
_WP = np.array([0.95047, 1.0, 1.08883])

def rgb2lab(rgb):
    c = rgb / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ _M.T / _WP
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16,
                     500 * (f[..., 0] - f[..., 1]),
                     200 * (f[..., 1] - f[..., 2])], -1)

def lab2rgb(lab):
    fy = (lab[..., 0] + 16) / 116
    f = np.stack([fy + lab[..., 1] / 500, fy, fy - lab[..., 2] / 200], -1)
    xyz = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * _WP
    c = np.clip(xyz @ _Mi.T, 0, 1)
    c = np.where(c > 0.0031308, 1.055 * c ** (1 / 2.4) - 0.055, 12.92 * c)
    return np.clip(c * 255 + 0.5, 0, 255).astype(np.uint8)

# ---------- 통계 ----------
def load(path):
    return np.asarray(ImageOps.exif_transpose(Image.open(path)).convert("RGB"), dtype=np.float64)

def stats(lab):
    s = lab[::4, ::4].reshape(-1, 3)        # 속도용 샘플링
    a, b = s[:, 1], s[:, 2]
    return {"L": np.percentile(s[:, 0], PCTS).tolist(),
            "a": float(np.median(a)), "b": float(np.median(b)),
            "chroma": float(np.sqrt(a.var() + b.var()))}

def make_profile(paths):
    st = [stats(rgb2lab(load(p))) for p in paths]
    return {"desc": f"기준 사진 {len(st)}장에서 생성",
            "L": np.mean([s["L"] for s in st], 0).round(2).tolist(),
            "a": round(float(np.mean([s["a"] for s in st])), 2),
            "b": round(float(np.mean([s["b"] for s in st])), 2),
            "chroma": round(float(np.mean([s["chroma"] for s in st])), 2)}

# ---------- 보정 ----------
def apply_tone(rgb, tone, strength=1.0):
    lab = rgb2lab(rgb)
    s = stats(lab)
    k = float(np.clip(strength, 0, 1))
    # 1) 밝기: 백분위 기준점 매핑(단조 곡선) → 하이라이트 날림 방지
    src = np.maximum.accumulate(np.array(s["L"]) + np.arange(len(PCTS)) * 1e-3)
    dst = np.maximum.accumulate(np.array(tone["L"]))
    xs = np.concatenate([[0], src, [100]]); ys = np.concatenate([[0], dst, [100]])
    L = lab[..., 0]
    lab[..., 0] = L + k * (np.interp(L, xs, ys) - L)
    # 2) 색온도: 사진별 색캐스트(노란 조명·푸른 그늘)를 목표 색 중심으로 이동
    for ch, key in ((1, "a"), (2, "b")):
        lab[..., ch] += k * (tone[key] - s[key])
    # 3) 채도: 비율 제한(0.75~1.35)으로 과보정 방지
    ratio = np.clip(tone["chroma"] / max(s["chroma"], 1e-6), 0.75, 1.35)
    ratio = 1 + k * (ratio - 1)
    ma, mb = np.median(lab[..., 1]), np.median(lab[..., 2])
    lab[..., 1] = ma + (lab[..., 1] - ma) * ratio
    lab[..., 2] = mb + (lab[..., 2] - mb) * ratio
    return lab2rgb(lab)

def get_tone(arg):
    if arg in PRESETS: return PRESETS[arg]
    p = Path(arg)
    if p.suffix.lower() == ".json": return json.loads(p.read_text(encoding="utf-8"))
    if p.suffix.lower() in EXTS: return make_profile([p])   # 기준 사진 1장 직접 지정
    sys.exit(f"톤을 찾을 수 없음: {arg} (프리셋명, .json, 이미지 파일 중 하나)")

def iter_images(inputs):
    for i in inputs:
        p = Path(i)
        if p.is_dir():
            yield from sorted(x for x in p.rglob("*") if x.suffix.lower() in EXTS and "_톤보정" not in str(x) and not x.name.startswith("_"))
        elif p.suffix.lower() in EXTS:
            yield p

def contact_sheet(pairs, out, w=360):
    rows = []
    for a, b in pairs:
        h = int(a.shape[0] * w / a.shape[1])
        ia = Image.fromarray(a.astype(np.uint8)).resize((w, h)); ib = Image.fromarray(b).resize((w, h))
        r = Image.new("RGB", (w * 2 + 10, h), "white"); r.paste(ia, (0, 0)); r.paste(ib, (w + 10, 0)); rows.append(r)
    H = sum(r.height for r in rows) + 10 * (len(rows) - 1)
    sheet = Image.new("RGB", (w * 2 + 10, H), "white"); y = 0
    for r in rows: sheet.paste(r, (0, y)); y += r.height + 10
    sheet.save(out, quality=90)

def main():
    ap = argparse.ArgumentParser(description="사진 톤 일괄 맞춤")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("profile", help="기준 사진으로 톤 프로필(JSON) 생성")
    p1.add_argument("refs", nargs="+"); p1.add_argument("-o", "--out", default="tone.json")
    p2 = sub.add_parser("apply", help="사진/폴더에 톤 적용")
    p2.add_argument("inputs", nargs="+"); p2.add_argument("-o", "--out", default="out")
    p2.add_argument("--tone", required=True, help="프리셋명 | 프로필.json | 기준사진.jpg")
    p2.add_argument("--strength", type=float, default=0.85, help="0~1, 기본 0.85")
    p2.add_argument("--quality", type=int, default=95)
    p2.add_argument("--no-sheet", action="store_true", help="전/후 비교 시트 생략")
    sub.add_parser("presets", help="프리셋 목록")
    a = ap.parse_args()

    if a.cmd == "presets":
        for k, v in PRESETS.items(): print(f"{k:15s} {v['desc']}")
    elif a.cmd == "profile":
        prof = make_profile(list(iter_images(a.refs)))
        Path(a.out).write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"저장: {a.out}\n{json.dumps(prof, ensure_ascii=False)}")
    else:
        tone = get_tone(a.tone); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
        pairs = []
        for p in iter_images(a.inputs):
            src = load(p); res = apply_tone(src.copy(), tone, a.strength)
            dst = out / (p.stem + ".jpg")
            Image.fromarray(res).save(dst, quality=a.quality, subsampling=0)
            print(f"완료: {p.name} -> {dst}"); pairs.append((src, res))
        if pairs and not a.no_sheet:
            contact_sheet(pairs[:12], out / "_before_after.jpg"); print(f"비교 시트: {out/'_before_after.jpg'}")

if __name__ == "__main__":
    main()
