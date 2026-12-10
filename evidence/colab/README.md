# Google Colab run – 10 Dec 2026

Interim group test evidence while BITS Prayogshala was unavailable. **This is not the
Prayogshala evidence the brief asks for**; re-run the same cells on Prayogshala and add those
screenshots to `evidence/` before submission.

- Environment: Google Colab, Python 3.13.18, pytest 9.2.0
- Run by: BOLLA MADHU BABU (2025AA05560), from a fresh clone of `main`
- Result: **133 passed**

| File | Cell | Shows |
|---|---|---|
| `01_colab_clone_and_setup.jpg` | `git clone`, `%cd`, `%pip install` | Repository cloned and requirements installed |
| `02_colab_seed_data.jpg` | `python3 -m data.seed --reset` | 5 users and 8 NCRs loaded |
| `03_colab_pytest_133_passed.jpg` | `python3 -m pytest -v` | Scenario and negative tests (TS1–TS5, NEG1–NEG3) passing; **133 passed** |
| `04_colab_d3_transcripts.jpg` | `scripts/test_report.py && scripts/generate_transcripts.py` | The five D3 use-case conversations |
