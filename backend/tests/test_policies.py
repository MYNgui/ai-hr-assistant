import json
from pathlib import Path
from uuid import uuid4

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject, DictionaryObject
from io import BytesIO

from app.accounts import Role
from app.chat import provider
from app.policies.documents import split_document

ROOT = "/api/policies"
SAMPLE = (Path(__file__).parents[2] / "examples/Annual Leave Policy.docx").read_bytes()


def upload(client, data=SAMPLE, name="Annual.docx"):
    return client.post(ROOT, files={"file": (name, data)})


@pytest.fixture(autouse=True)
def demo(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "demo")
    monkeypatch.setattr(provider, "sleep", lambda _: None)


def test_publication_and_history(browser, account):
    assert browser.get(ROOT).status_code == 401
    browser.post("/api/auth/login", json=account(Role.hr))
    data = SAMPLE + uuid4().bytes
    result = upload(browser, data)
    assert result.status_code == 201, result.text
    path = ROOT + "/" + result.json()["id"]
    assert upload(browser, data).status_code == 409
    employee = account(Role.employee)
    browser.post("/api/auth/login", json=employee)
    assert browser.get(path).content == data
    assert upload(browser).status_code == browser.delete(path).status_code == 403
    for question in ("What is the annual leave policy?", "年假有多少天？"):
        stream = browser.post("/api/chat/stream", json={"message": question})
        events = [json.loads(line) for line in stream.text.splitlines()]
        sources = events[-1]["sources"]
        assert sources and "16 days" in sources[0]["text"], events
        assert "16 days" in "".join(e["delta"] for e in events[:-1])
    personal = browser.post("/api/chat/stream", json={"message": "How many annual leave days do I have?"})
    assert json.loads(personal.text.splitlines()[-1])["sources"] == []
    medical = browser.post("/api/chat/stream", json={"message": "What is the medical leave policy?"})
    assert all(s["filename"] != "Annual.docx" for s in json.loads(medical.text.splitlines()[-1])["sources"])
    history = "/api/chat/conversations/" + events[-1]["done"]["id"]
    browser.post("/api/auth/login", json=account())
    assert browser.delete(path).status_code == 204
    assert browser.get(path).status_code == 404
    browser.post("/api/auth/login", json=employee)
    assert browser.get(history).json()[0]["sources"] == sources


def test_bad_files_and_missing_evidence(client):
    assert upload(client, b"invalid", "a.pdf").status_code == 422
    assert upload(client, b"invalid").status_code == 422
    assert upload(client, b"x", "file.exe").status_code == 415
    assert upload(client, bytes(5 * 1024 * 1024 + 1)).status_code == 413
    stream = client.post("/api/chat/stream", json={"message": "What is the Mars rover parking policy?"})
    assert json.loads(stream.text.splitlines()[-1])["sources"] == []


def test_pdf_page_and_overlap():
    writer = PdfWriter()
    writer.add_blank_page(width=540, height=720)
    page = writer.add_blank_page(width=540, height=720)
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): DictionaryObject({
            NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica")})})})
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 12 Tf 30 600 Td (" + b"Medical leave. " * 50 + b") Tj ET")
    page[NameObject("/Contents")] = content
    output = BytesIO()
    writer.write(output)
    chunks = split_document("medical.pdf", output.getvalue())
    assert len(chunks) == 2 and chunks[0][0] == 2
    assert chunks[0][1][-64:] == chunks[1][1][:64]
