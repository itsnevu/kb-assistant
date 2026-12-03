import pytest

from core.chunker import chunk_text, count_tokens


def test_empty_text_returns_no_chunks():
    assert chunk_text("") == []
    assert chunk_text("   \n ") == []


def test_short_text_single_chunk_with_metadata():
    ch = chunk_text("Cuti tahunan 14 hari.")
    assert len(ch) == 1
    c = ch[0]
    assert c["index"] == 0 and c["start"] == 0 and c["tokens"] == 4
    assert c["text"] == "Cuti tahunan 14 hari."


def test_long_text_respects_size_and_overlap():
    text = " ".join(f"Kalimat nomor {i} membahas prosedur pengadaan barang." for i in range(200))
    ch = chunk_text(text, size=700, overlap=140)
    assert len(ch) > 5
    assert all(len(c["text"]) <= 700 for c in ch)
    assert [c["index"] for c in ch] == list(range(len(ch)))
    for a, b in zip(ch, ch[1:]):
        assert b["start"] < a["end"], "chunk berikutnya harus tumpang tindih"
        assert a["end"] - b["start"] <= 160
    assert ch[0]["start"] == 0 and ch[-1]["end"] == len(text)


def test_prefers_paragraph_boundary():
    para1 = "A" * 500
    text = para1 + "\n\n" + "B kata " * 100
    ch = chunk_text(text, size=700, overlap=140)
    assert ch[0]["text"] == para1


def test_offsets_match_source_text():
    text = "Paragraf satu tentang cuti.\n\n" + "Isi panjang tentang lembur. " * 60
    for c in chunk_text(text, 300, 60):
        assert text[c["start"]:c["end"]].strip() == c["text"]


def test_invalid_params():
    with pytest.raises(ValueError):
        chunk_text("abc", size=100, overlap=100)


def test_count_tokens():
    assert count_tokens("Rp10.000.000 untuk 3 vendor") == 6
