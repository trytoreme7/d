---
name: photo-tone-match
description: 여러 사진의 톤(밝기·색온도·채도)을 기준 사진 또는 프리셋(airbnb_bright, clean_white, warm_cozy, natural)에 맞춰 일괄 보정할 때 사용. '사진 톤 맞춰줘', '에어비앤비 사진 보정', '사진 색감 통일' 요청 시 적용.
---
1. 사용자가 기준 사진을 주면 `--tone 기준.jpg`(여러 장이면 `profile`로 JSON 생성), 말로 톤을 설명하면 가장 가까운 프리셋 선택(목록: `python tone_match.py presets`). 맞는 프리셋이 없으면 PRESETS 값을 조정한 JSON을 만들어 사용.
2. `python tone_match.py apply <입력> -o <출력> --tone <톤> --strength 0.85` 실행.
3. `_before_after.jpg`를 열어 결과 확인 후 과하면 strength를 낮춰 재실행.
4. 원본은 덮어쓰지 않는다.
