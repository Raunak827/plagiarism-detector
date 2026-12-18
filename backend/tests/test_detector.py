import os
from contextlib import closing
from unittest.mock import Mock
from uuid import uuid4

import pymupdf as fitz
import psycopg2
import pytest
from fastapi.testclient import TestClient

import main
import build_index
from ingestion import extract_and_chunk_pdf

SOURCE = "The red fox jumps over the sleeping dog."
PARAPHRASE = "A sleeping dog is leapt over by a red fox."
OTHER = "Volcanic eruptions release sulfur dioxide into the atmosphere."


def pdf(text):
    with fitz.open() as doc:
        doc.new_page().insert_text((50, 50), text)
        return doc.tobytes()


def upload(data, filename="test.pdf", mime="application/pdf"):
    return TestClient(main.app).post("/analyze", files={"file": (filename, data, mime)})


@pytest.mark.parametrize("data,name,mime,status", [
    (b"", "empty.pdf", "application/pdf", 400),
    (b"%PDF-broken", "broken.pdf", "application/pdf", 400),
    (b"not pdf", "fake.pdf", "application/pdf", 400),
    (pdf(""), "blank.pdf", "application/pdf", 400),
    (pdf(SOURCE), "wrong.txt", "application/pdf", 415),
    (pdf(SOURCE), "wrong.pdf", "text/plain", 415),
])
def test_invalid(data, name, mime, status):
    assert upload(data, name, mime).status_code == status


def test_oversize(monkeypatch):
    monkeypatch.setattr(main, "MAX_BYTES", 10)
    assert upload(pdf(SOURCE)).status_code == 413


@pytest.mark.parametrize("answer,expected", [
    (" true ", True), ("FALSE", False), ("maybe", None), ("", None), (None, None)
])
def test_gemini(answer, expected):
    client = Mock()
    client.models.generate_content.return_value.text = answer
    assert main.evaluate_edge_case(client, SOURCE, PARAPHRASE) is expected
    assert client.models.generate_content.call_args.kwargs["model"] == main.GEMINI_MODEL


def test_partial(monkeypatch):
    state = Mock()
    state.corpus.search.return_value = [(0.9, "doc", SOURCE)]
    state.client.models.generate_content.side_effect = TimeoutError()
    monkeypatch.setattr(main.app, "state", state)
    result = upload(pdf(PARAPHRASE)).json()
    assert result["status"] == "Partial"
    assert result["results"][0]["is_plagiarized"] is None
    assert main.evaluate_edge_case(None, SOURCE, OTHER) is None


def test_limit():
    state = Mock()
    state.corpus.search.return_value = [(0.9, "doc", SOURCE)] * 6
    state.client.models.generate_content.return_value.text = "false"
    data = {"chunks": [{"chunk_text": PARAPHRASE} for _ in range(6)], "raw_text": ""}
    results = main.compare(data, state)["results"]
    assert [c["is_plagiarized"] for c in results] == [False] * 5 + [None]


def test_cors():
    response = TestClient(main.app).options("/analyze", headers={
        "Origin": "https://untrusted.invalid", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="requires test PostgreSQL")
def test_real_corpus(monkeypatch):
    url = os.environ["TEST_DATABASE_URL"]
    schema = "test_" + uuid4().hex
    model = build_index.load_model()
    corpus = main.Corpus()
    doc = str(uuid4())
    documents = {doc: extract_and_chunk_pdf(pdf(SOURCE))["chunks"]}
    params = dict(dsn=url, options=f"-c search_path={schema}")
    monkeypatch.setattr(main, "db_params", lambda: params)
    with closing(psycopg2.connect(url)) as conn:
        with conn, conn.cursor() as cur:
            cur.execute(f"CREATE SCHEMA {schema}")
            cur.execute(f"SET search_path TO {schema}")
        try:
            for _ in range(2):
                build_index.publish(conn, model, documents)
            vectors = main.encode(model, [SOURCE, PARAPHRASE, OTHER])
            hits = corpus.search(vectors)
            assert corpus.index.ntotal == 1
            assert hits[0][0] <= main.DIRECT
            assert hits[1][0] <= main.BORDERLINE
            assert hits[2][0] > main.BORDERLINE
            changed = {doc: extract_and_chunk_pdf(pdf(OTHER))["chunks"]}
            with monkeypatch.context() as m:
                m.setattr(build_index.faiss, "serialize_index", Mock(side_effect=OSError()))
                with pytest.raises(OSError):
                    build_index.publish(conn, model, changed)
            assert main.Corpus().search(vectors) == hits
            build_index.publish(conn, model, changed)
            assert corpus.search(vectors)[2][0] <= main.DIRECT
            assert corpus.index.ntotal == 1
        finally:
            with conn, conn.cursor() as cur:
                cur.execute(f"DROP SCHEMA {schema} CASCADE")


def test_page_offsets():
    with fitz.open() as doc:
        for text in (SOURCE, OTHER):
            doc.new_page().insert_text((50, 50), text)
        data = extract_and_chunk_pdf(doc.tobytes())
    assert len(data["chunks"]) == 2
    for chunk in data["chunks"]:
        assert data["raw_text"][chunk["start_char"]:chunk["end_char"]] == chunk["chunk_text"]


def test_encrypted():
    with fitz.open() as doc:
        doc.new_page().insert_text((50, 50), SOURCE)
        encrypted = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="test")
    assert upload(encrypted).status_code == 400


@pytest.mark.parametrize("distance,expected,calls", [
    (0.599, True, 0), (0.6, True, 0), (0.601, None, 1),
    (1.199, None, 1), (1.2, None, 1), (1.201, False, 0)
])
def test_thresholds(distance, expected, calls):
    state = Mock()
    state.corpus.search.return_value = [(distance, "doc", SOURCE)]
    state.client.models.generate_content.return_value.text = "unexpected"
    result = main.compare({"chunks": [{"chunk_text": OTHER}], "raw_text": OTHER}, state)
    assert result["results"][0]["is_plagiarized"] is expected
    assert state.client.models.generate_content.call_count == calls
    assert (result["status"] == "Partial") == (expected is None)


def test_no_internal_error_leaks(monkeypatch):
    state = Mock()
    state.corpus.search.side_effect = RuntimeError("sensitive connection information")
    monkeypatch.setattr(main.app, "state", state)
    response = upload(pdf(SOURCE))
    assert response.status_code == 503
    assert "sensitive" not in response.text


def test_too_many_pages():
    with fitz.open() as doc:
        for _ in range(101):
            doc.new_page()
        assert upload(doc.tobytes()).status_code == 400


def test_environment(monkeypatch):
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError):
        main.db_params()
    monkeypatch.setenv("POSTGRES_PASSWORD", "temporary")
    assert main.db_params()["password"] == "temporary"
    monkeypatch.setenv("DATABASE_URL", "postgresql:///test")
    assert main.db_params()["dsn"] == "postgresql:///test"


@pytest.mark.parametrize("code, calls", [(504, 2), (503, 2), (429, 1), (403, 1)])
def test_gemini_retry_policy(monkeypatch, code, calls):
    monkeypatch.setattr(main.time, "sleep", Mock())
    monkeypatch.setattr(main, "GEMINI_MODEL", "gemini-3.8-flash")
    error = Exception("simulated API failure")
    error.code = code
    client = Mock()
    generate = client.models.generate_content
    generate.side_effect = [error, Mock(text="false")]
    result = main.evaluate_edge_case(client, SOURCE, OTHER)
    assert generate.call_count == calls
    assert [call.kwargs["model"] for call in generate.call_args_list] == [
        "gemini-3.8-flash", "gemini-3.5-flash-lite"
    ][:calls]
    assert result is (False if calls == 2 else None)


def test_review_deadline(monkeypatch):
    client = Mock()
    monkeypatch.setattr(main.time, "monotonic", lambda: 10)
    assert main.evaluate_edge_case(client, SOURCE, OTHER, deadline=10) is None
    client.models.generate_content.assert_not_called()
    main.evaluate_edge_case(client, SOURCE, OTHER, deadline=15)
    config = client.models.generate_content.call_args.kwargs["config"]
    assert config.http_options.timeout == 5000
