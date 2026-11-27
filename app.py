"""Streamlit entry point for the fictional support ticket review workspace."""
import os

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from src.drafting import DraftStatus, GroqDraftGenerator, draft_reply
from src.engine import TicketEngine


SAMPLES = {
    "Broken headphones": "My headphones arrived broken. Can I get a replacement?",
    "Projector return": "Can I still return an unused projector I received twenty days ago?",
    "Missing parcel": "Tracking says my parcel was delivered, but I haven't received it. What should I check?",
    "Duplicate payment": "Two separate payments for my order have posted to the same card. Can you review the duplicate charge?",
    "Sponsorship inquiry": "Do you sponsor chess tournaments?",
}


@st.cache_resource
def engine():
    return TicketEngine()


def provider_settings():
    values = []
    for name in ("GROQ_API_KEY", "GROQ_MODEL"):
        value = os.getenv(name)
        if not value:
            try:
                value = st.secrets.get(name, "")
            except StreamlitSecretNotFoundError:
                value = ""
        values.append(value.strip())
    return tuple(values)


def clear_review():
    for key in ("analysis", "result", "edited_reply", "approved", "ticket_error", "retry_error"):
        st.session_state.pop(key, None)


def select_ticket():
    st.session_state.ticket = SAMPLES[st.session_state.sample]
    clear_review()


def reopen():
    st.session_state.approved = False


def approve():
    st.session_state.approved = bool(st.session_state.edited_reply.strip())


def main():
    st.set_page_config(page_title="Support Ticket Copilot", page_icon="🎧", layout="wide")
    st.html("""<style>
    .stMainBlockContainer{max-width:1120px;padding-top:3.25rem;padding-bottom:3rem}
    h1{letter-spacing:-.045em}
    :is(button,textarea,input,summary,a,[tabindex]):focus-visible{outline:3px solid #9adcd2!important;outline-offset:2px}
    @media(max-width:700px){.stMainBlockContainer{padding:3.2rem 1rem 2rem}}
    @media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;animation-duration:.01ms!important;transition-duration:.01ms!important}}
    </style>""")
    st.title("Support Ticket Copilot")
    st.caption("Review fictional store tickets against the policy before approving a reply.")
    state = st.session_state
    state.setdefault("ticket", next(iter(SAMPLES.values())))
    with st.container(border=True):
        st.selectbox("Sample ticket", list(SAMPLES), key="sample", on_change=select_ticket)
        st.text_area("Fictional customer ticket", key="ticket", on_change=clear_review, height=90, max_chars=4000)
        if "analysis" not in state and "ticket_error" not in state:
            try:
                state.analysis = engine().analyze(state.ticket)
            except ValueError as exc:
                state.ticket_error = str(exc)
        if "ticket_error" in state:
            st.warning(state.ticket_error)
            return
        analysis = state.analysis
        st.markdown(f"Predicted category · **{analysis.category}**")

    evidence, review = st.columns(2, gap="medium")
    result = state.get("result")
    with evidence:
        st.subheader("Policy evidence")
        if not analysis.passages:
            st.info("No matching policy passages. Review this ticket manually.")
        cited_ids = {p.id for p in result.citations} if result else set()
        for passage in analysis.passages:
            with st.container(border=True):
                st.caption(passage.title)
                st.markdown(f"**{passage.heading}**")
                st.write(passage.text)
                if passage.id in cited_ids:
                    st.caption("Cited in generated draft")
    with review:
        st.subheader("Reply review")
        key, model = provider_settings()
        if not key or not model:
            st.info("Drafting is offline. Configure GROQ_API_KEY and GROQ_MODEL to generate a reply.")
        can_draft = bool(key and model and analysis.passages)
        if st.button("Generate draft", type="primary", disabled=not can_draft):
            with st.spinner("Drafting from policy evidence…"):
                attempt = draft_reply(analysis, GroqDraftGenerator(api_key=key, model=model))
            if result and result.reply and not attempt.reply:
                state.retry_error = attempt.message + " Your previous reply is still available."
            else:
                state.pop("retry_error", None)
                state.result = attempt
                state.edited_reply = attempt.reply
                state.approved = False
            st.rerun()
        if state.get("retry_error"):
            st.warning(state.retry_error)
        if result is None:
            return
        if result.status not in (DraftStatus.READY, DraftStatus.NEEDS_INFORMATION):
            st.warning(result.message)
            return
        st.caption(result.message)
        st.text_area("Reply to customer", key="edited_reply", height=160, on_change=reopen)
        st.caption("Draft sources · " + " · ".join(p.heading for p in result.citations))
        st.button("Approve reply", disabled=bool(state.get("approved")) or not state.edited_reply.strip(),
                  on_click=approve)
        if state.get("approved"):
            st.success("Approved for this session.")


if __name__ == "__main__":
    main()
