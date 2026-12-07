# 사진 톤 일괄 맞춤 (tone_match.py)

기준 톤(프리셋 또는 기준 사진)을 정하면 어떤 사진이든 같은 밝기·색온도·채도로 맞춥니다.
필요 패키지: `pip install pillow numpy`

## 사용법
```bash
python tone_match.py presets                                   # 프리셋 목록
python tone_match.py apply 사진폴더/ -o 결과/ --tone airbnb_bright  # 프리셋으로
python tone_match.py apply 사진폴더/ -o 결과/ --tone 기준.jpg        # 기준 사진 1장으로
python tone_match.py profile 기준1.jpg 기준2.jpg -o 우리숙소.json    # 여러 장 평균 → 프로필 저장
python tone_match.py apply 사진폴더/ -o 결과/ --tone 우리숙소.json --strength 0.7
```
- `--strength` 0~1 (기본 0.85): 낮출수록 원본 유지
- 결과 폴더에 `_before_after.jpg`(전/후 비교) 자동 생성
- 원본 파일은 수정하지 않음

## 맞추는 항목
| 항목 | 방식 |
|---|---|
| 밝기·대비 | Lab 밝기 7개 백분위점을 목표값으로 매핑 (하이라이트 날림 방지) |
| 색온도·색캐스트 | Lab a/b 중앙값을 목표값으로 이동 (노란 조명, 푸른 그늘 보정) |
| 채도 | 목표 대비 비율로 조정, 0.75~1.35배로 제한 |

## 한계
- 전역 보정만 함: 창밖 노출(HDR), 수직 보정, 부분 보정은 안 함
- 기준 사진과 구도·피사체가 크게 다르면(예: 야경 ↔ 주간 거실) 결과가 어색할 수 있음 → 공간 유형별 기준 사진 권장
