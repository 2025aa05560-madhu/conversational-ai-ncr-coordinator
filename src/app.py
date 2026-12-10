"""Streamlit chat UI (Member 1 – UI & integration).

Run from the repo root:
    streamlit run src/app.py

On Prayogshala / a remote server add:
    streamlit run src/app.py --server.port 8501 --server.address 0.0.0.0
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:          # `streamlit run src/app.py` only adds src/
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from src.llm_client import get_llm_from_env, load_env_file  # noqa: E402

load_env_file(str(ROOT / ".env"))      # before importing modules that read settings

from data.seed import seed  # noqa: E402
from src.db.repository import DEFAULT_DB_PATH, NCRRepository, RepositoryError  # noqa: E402
from src.dialogue import DialogueManager  # noqa: E402
from src.logging_utils import TranscriptLogger, transcript_markdown  # noqa: E402

BADGES = {
    "SUCCESS": ":green[**✅ SUCCESS**]",
    "BLOCKED": ":red[**⛔ BLOCKED**]",
    "PENDING": ":orange[**⏳ PENDING APPROVAL**]",
    "FAILED": ":red[**❌ FAILED**]",
    "SIMULATED": ":violet[**🧪 SIMULATED**]",
    "CLARIFY": ":blue[**❓ NEEDS DETAIL**]",
    "INFO": ":gray[**ℹ️ INFO**]",
}
EXAMPLES = [
    "help",
    "I want to raise an NCR",
    "show NCR-003",
    "close NCR-003",
    "close NCR-004",
    "show open NCRs in Block B older than 7 days",
]

st.set_page_config(page_title="NCR Closure Coordinator – Group 53", page_icon="🏗️", layout="wide")


# ------------------------------------------------------------------ setup --
@st.cache_resource
def get_repo(db_path: str) -> NCRRepository:
    repo = NCRRepository(db_path)
    repo.init_schema()
    if not repo.list_users():
        seed(repo)
    return repo


def new_conversation(repo: NCRRepository) -> None:
    st.session_state.dm = DialogueManager(repo, llm=get_llm_from_env())
    st.session_state.messages = []
    st.session_state.logger = TranscriptLogger()


def reset_demo_data(db_path: str) -> None:
    get_repo(db_path).close()
    get_repo.clear()
    Path(db_path).unlink(missing_ok=True)


try:
    repo = get_repo(DEFAULT_DB_PATH)
    users = repo.list_users()
except RepositoryError as exc:
    st.error(f"❌ FAILED – could not open the database at {DEFAULT_DB_PATH}: {exc}")
    st.stop()

if "dm" not in st.session_state:
    new_conversation(repo)
dm: DialogueManager = st.session_state.dm

# ---------------------------------------------------------------- sidebar --
with st.sidebar:
    st.header("🏗️ NCR Coordinator")
    st.caption("Group 53 · Conversational AI (AIMLCZG521)")

    labels = {u["username"]: f"{u['full_name']}" for u in users}
    user = st.selectbox("Signed in as", list(labels), format_func=labels.get, key="user")
    role = next(u["role"] for u in users if u["username"] == user)
    st.caption(f"Role: **{role.replace('_', ' ')}**")

    llm = dm.llm
    st.caption("NLU: rules" + (f" + LLM fallback ({llm.model})" if llm else " only (no LLM configured)"))

    st.subheader("Try")
    for ex in EXAMPLES:
        if st.button(ex, key=f"ex_{ex}"):
            st.session_state.queued = ex

    st.subheader("Conversation context")
    st.json(dm.state.snapshot(), expanded=False)

    c1, c2 = st.columns(2)
    if c1.button("New chat"):
        new_conversation(repo)
        st.rerun()
    if c2.button("Reset data", help="Delete the database and reload demo data"):
        reset_demo_data(DEFAULT_DB_PATH)
        for key in ("dm", "messages", "logger"):
            st.session_state.pop(key, None)
        st.rerun()

    if dm.state.turns:
        st.download_button(
            "Download transcript (.md)",
            transcript_markdown(dm.state.turns, notes=f"Session {st.session_state.logger.session}"),
            file_name=f"{st.session_state.logger.session}.md",
            mime="text/markdown",
        )

# ------------------------------------------------------------------- main --
chat_tab, register_tab, audit_tab = st.tabs(["💬 Chat", "📋 NCR register", "🧾 Audit log"])

with chat_tab:
    if not st.session_state.messages:
        st.info("Ask me to raise, update, query or close an NCR. Type **help** for examples.")

    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            if m["role"] == "assistant":
                st.markdown(BADGES.get(m["status"], m["status"]))
            st.markdown(m["content"].replace("\n", "  \n"))
            for desc, status in m.get("actions", []):
                st.caption(f"• {desc} → {BADGES.get(status, status)}")

    typed = st.chat_input("Type a message, e.g. 'close NCR-004'")
    text = typed if typed is not None else st.session_state.pop("queued", None)
    if text is not None:
        st.session_state.messages.append({"role": "user", "content": f"**{user}:** {text}"})
        resp = dm.handle(text, user=user)
        st.session_state.messages.append({
            "role": "assistant", "content": resp.text, "status": resp.status, "actions": resp.actions,
        })
        st.session_state.logger.log(dm.state.turns[-1])
        st.rerun()

with register_tab:
    try:
        rows = repo.list_ncrs()
        st.dataframe(
            [{k: r[k] for k in ("ncr_id", "status", "block", "location", "severity", "title",
                                "raised_by", "raised_at", "closed_by")} for r in rows],
            hide_index=True,
        )
    except RepositoryError as exc:
        st.error(f"❌ FAILED – {exc}")

with audit_tab:
    try:
        st.dataframe(repo.list_audit(limit=200), hide_index=True)
    except RepositoryError as exc:
        st.error(f"❌ FAILED – {exc}")
