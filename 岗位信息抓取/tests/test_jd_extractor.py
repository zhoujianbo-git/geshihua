import os
from pathlib import Path
from src.jobs.jd_extractor import clean, split_jd, extract_from_html

FIX = Path(__file__).parent / "fixtures"

def test_clean_strips_tags():
    assert clean("<p>你好\u00a0</p>") == "你好"

def test_split_jd_with_markers():
    desc = "岗位职责：做AI\n任职要求：会Python"
    resp, req = split_jd(desc)
    assert "做AI" in resp
    assert "会Python" in req

def test_split_jd_no_markers_heuristic():
    desc = "AAA\nBBB\nCCC\nDDD\nEEE\nFFF\nGGG\nHHH\nIII\nJJJ"
    resp, req = split_jd(desc)
    assert resp and req

def test_extract_from_jsonld():
    html = (FIX / "sample_jd_jsonld.html").read_text(encoding="utf-8")
    resp, req = extract_from_html(html)
    assert "AI Agent" in resp
    assert "Python" in req
