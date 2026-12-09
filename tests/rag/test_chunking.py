from contract_tracker.rag.chunking import MAX_CHUNK_CHARACTERS, chunk_text, document_title, is_heading
from tests.rag.helpers import ELEVATOR, SAAS


def test_headings_are_sections_not_sub_clauses() -> None:
    assert is_heading("§ 7 Försäkring")
    assert is_heading("9. TERM AND TERMINATION")
    assert is_heading("BILAGA 2 – SÄRSKILDA VILLKOR")
    assert is_heading("AVTALSTID OCH UPPSÄGNING")
    assert not is_heading("9.1 Either party may give notice")
    assert not is_heading("Avtalet gäller i tre år och sägs upp skriftligen.")
    assert not is_heading("")


def test_every_chunk_knows_its_section_and_offsets_point_into_the_source() -> None:
    chunks = chunk_text(ELEVATOR)
    for chunk in chunks:
        assert ELEVATOR[chunk.start:chunk.end].strip() == chunk.text
        assert chunk.page is None
    insurance = next(chunk for chunk in chunks if "ansvarsförsäkring" in chunk.text)
    assert insurance.heading == "§ 7 Försäkring"
    assert "garanti" not in insurance.text


def test_a_clause_is_never_cut_between_its_number_and_its_text() -> None:
    chunks = chunk_text(SAAS)
    data = next(chunk for chunk in chunks if "European Economic Area" in chunk.text)
    assert "4.1 Customer Data shall be hosted within the European Economic Area." in data.text


def test_long_clauses_are_split_at_sentence_ends_within_the_limit() -> None:
    sentence = "Leverantören ska utföra arbetet fackmässigt och enligt gällande föreskrifter. "
    text = "§ 3 Utförande\n" + sentence * 60
    chunks = chunk_text(text)
    assert len(chunks) > 1
    assert all(len(chunk.text) <= MAX_CHUNK_CHARACTERS * 2 for chunk in chunks)
    assert all(chunk.text.endswith(".") for chunk in chunks)
    assert " ".join(chunk.text for chunk in chunks).count("fackmässigt") == 60


def test_pdf_pages_are_tracked() -> None:
    first = "§ 1 Parter\nA och B.\n" + "x " * 200 + "\n"
    second = "§ 2 Avtalstid\nAvtalet gäller i två år.\n"
    chunks = chunk_text(first + second, page_starts=[0, len(first)])
    assert next(chunk for chunk in chunks if "två år" in chunk.text).page == 2


def test_document_title_is_the_first_line() -> None:
    assert document_title("\n\n  SERVICEAVTAL – HISSAR \n§ 1") == "SERVICEAVTAL – HISSAR"
