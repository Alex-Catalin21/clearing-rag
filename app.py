"""Demo page.

Run:  streamlit run app.py
"""

import streamlit as st
from botocore.exceptions import BotoCoreError, ClientError

from clearing_rag.ask import Answer, ask

EXAMPLES = [
    "Which counterparties must clear OTC derivatives under EMIR?",
    "How long must a CCP keep its records?",
    "What is the maximum GDPR fine?",
]


def use_example(question: str) -> None:
    st.session_state.question = question
    st.session_state.run = True


def show(answer: Answer) -> None:
    if answer.refused:
        st.warning(answer.text)
    else:
        st.markdown(answer.text.replace("$", r"\$"))
    if answer.stop_reason == "max_tokens":
        st.caption("This answer was cut off at the length limit.")

    st.subheader("Closest passages" if answer.refused else "Sources")
    for hit in answer.hits:
        chunk = hit.chunk
        cited = chunk.citation in answer.citations
        part = f", part {chunk.part} of {chunk.parts}" if chunk.parts > 1 else ""
        label = f"{'✅ ' if cited else ''}{chunk.citation}{part}: {chunk.title}"
        with st.expander(label):
            st.caption(f"{chunk.division} · similarity {hit.similarity:.2f}")
            st.code(chunk.text.split("\n", 1)[1], language=None, wrap_lines=True)
    if answer.citations:
        st.caption("✅ = cited in the answer. The others were retrieved but not cited.")
    st.caption(
        f"{answer.model_id} · {answer.input_tokens} tokens in, {answer.output_tokens} out · "
        f"model time {answer.latency_ms / 1000:.1f} s"
    )


st.set_page_config(page_title="EMIR assistant", page_icon="⚖️")
st.title("EMIR assistant")
st.write(
    "Ask about EU clearing regulation (EMIR, Regulation (EU) No 648/2012). Answers cite the "
    "articles they come from. If the text found doesn't answer the question, it says so."
)

with st.form("ask"):
    st.text_input("Question", key="question", placeholder=EXAMPLES[0], max_chars=500)
    submitted = st.form_submit_button("Ask", type="primary")
st.caption("Or try an example:")
for example in EXAMPLES:
    st.button(example, on_click=use_example, args=(example,))

run_example = st.session_state.pop("run", False)
question = st.session_state.question.strip()
if (submitted or run_example) and question:
    try:
        with st.spinner("Searching the regulation..."):
            result = ask(question)
    except (ClientError, BotoCoreError) as e:
        if "Throttling" in str(e):
            st.error("AWS is limiting requests right now. Wait a minute and try again.")
        else:
            st.error(f"AWS request failed. Run scripts/check_setup.py to find out why.\n\n{e}")
    else:
        show(result)

st.divider()
st.caption("Based on the consolidated text of 17 January 2025. Not legal advice.")
