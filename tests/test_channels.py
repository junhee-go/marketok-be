import json
from pathlib import Path

import pytest

from app.channels.models import ChannelScoreRequest
from app.channels.scorer import score_channels

FIXTURE = Path(__file__).parent / "fixtures" / "fe-parity-cases.json"
CASES = json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_fixture_has_all_cases():
    assert len(CASES) == 360


@pytest.mark.parametrize("case", CASES, ids=lambda c: json.dumps(c["request"], ensure_ascii=False))
def test_matches_frontend(case):
    """fe-parity-cases.json 은 FE(marketok index.html)의 scoreChannels()를 실제로 돌려 만든 기대값.
    showroom을 안 보내면 점수·순서·이유 문구가 FE와 똑같아야 한다."""
    req = ChannelScoreRequest.model_validate(case["request"])
    actual = [{"id": s.id, "score": s.score, "why": s.why} for s in score_channels(req)]
    assert actual == case["expected"]


def post(client, body):
    return client.post("/api/channels", json=body)


def test_maker_with_showroom_ranks_place_and_karrot_higher(client):
    # 블로그 44+20+14=78, 플레이스 52+24=76, 당근 46+16+10=72, 인스타 58, 쇼츠 38
    r = post(client, {"bizType": "maker", "ages": ["40대", "50대 이상"], "why": ["맛·품질"], "showroom": True})
    assert r.status_code == 200
    ch = r.json()["channels"]
    assert [(c["id"], c["score"]) for c in ch] == [
        ("blog", 78), ("place", 76), ("karrot", 72), ("insta", 58), ("shorts", 38),
    ]
    assert ch[1]["why"] == '"근처 공방" 검색할 때 가장 먼저 보여요'
    assert ch[1]["breakdown"] == [
        {"label": "기본 점수", "points": 52},
        {"label": "찾아올 수 있는 쇼룸·매장", "points": 24},
    ]


def test_score_is_clamped_but_breakdown_keeps_raw_points(client):
    # 인스타 58+20+12+6=96(상한), 플레이스 52-30=22→28, 당근 46-20=26→28(하한). 동점은 설정 순서 유지
    ch = post(client, {"bizType": "shop", "ages": ["20대"], "why": ["분위기·사진"]}).json()["channels"]
    assert [(c["id"], c["score"]) for c in ch] == [
        ("insta", 96), ("shorts", 70), ("blog", 44), ("place", 28), ("karrot", 28),
    ]
    assert ch[3]["breakdown"][1]["points"] == -30


def test_response_matches_fe_scorelist_shape(client):
    item = post(client, {"bizType": "cafe"}).json()["channels"][0]
    assert set(item) == {"id", "name", "icon", "score", "why", "breakdown"}


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"bizType": "factory"},
        {"bizType": "cafe", "ages": ["60대"]},
        {"bizType": "cafe", "why": ["주차"]},
    ],
)
def test_rejects_invalid_input(client, body):
    assert post(client, body).status_code == 422
