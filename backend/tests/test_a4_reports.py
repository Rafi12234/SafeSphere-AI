from pathlib import Path
import subprocess,pytest
from app.a4_reports import _html,render_pdf

def manifest():
    return {"case_id":"fixture","title":"বাংলা প্রতিবেদন <script>","limitations":"Draft only",
        "evidence":[{"id":"fixture","sha256":"a"*64,"snapshot":{"text":"বাংলা মন্তব্য <img src='https://example.org'>",
        "assessment":{"payload":{"primary_label":"uncertain","coverage":"partial","explanation":"Fixture"}}}}],
        "legal":{"status":"abstain_no_reviewed_query_or_date","citations":[]},"reviewer_note":"", "requested_action":""}
def test_html_escapes_untrusted_text():
    html=_html(manifest(),1)
    assert "<script>" not in html and "<img src=" not in html and "&lt;script&gt;" in html
    assert "abstain_no_reviewed_query_or_date" in html

@pytest.mark.skipif(not Path("/usr/bin/weasyprint").is_file(),reason="Reviewed renderer not installed")
def test_bengali_embedded_pdf(tmp_path):
    data=render_pdf(manifest(),1)
    file=tmp_path/"fixture.pdf";file.write_bytes(data)
    fonts=subprocess.check_output(["pdffonts",str(file)]).decode()
    assert "Bengali" in fonts and "yes" in fonts
    out=subprocess.check_output(["pdftotext",str(file),"-"]).decode()
    assert "SafeSphere" in out and "বাংলা" in out
