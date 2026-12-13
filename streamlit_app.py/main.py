import streamlit as st  # pyright: ignore[reportMissingImports]

from app.agent.graph import run_migration
from app.core.container import create_migration_graph
from app.core.config import get_settings

st.set_page_config(page_title="MigrationIQ", page_icon="🔄", layout="wide")


@st.cache_resource(show_spinner="Connecting to the migration services…")
def migration_graph():
    """Build once per Streamlit server process and reuse across interactions."""
    return create_migration_graph(get_settings())


st.title("MigrationIQ")
st.caption(
    "Convert Oracle SQL and PL/SQL to PostgreSQL with retrieval-grounded conversion and validation."
)

with st.sidebar:
    st.header("About this workflow")
    st.markdown(
        "1. Detect Oracle-specific constructs\n"
        "2. Retrieve relevant migration guidance\n"
        "3. Convert with Gemini\n"
        "4. Validate and retry when needed"
    )

with st.form("migration_form"):
    oracle_sql = st.text_area(
        "Oracle SQL / PL/SQL",
        height=320,
        placeholder="Paste a query, procedure, function, trigger, or DDL statement…",
    )

    submitted = st.form_submit_button("Convert to postgresql", type="primary")

    if submitted:
        if not oracle_sql.strip():
            st.error("Enter the oracle script to convert:")
        else:
            try:
                with st.spinner("Analyzing, converting and vaidating..."):
                    result = run_migration(migration_graph(), oracle_sql)
                st.session_state["migration_result"] = result
            except Exception as exc:
                st.error(f"Migration failed:{exc}")
                st.info(
                    "Check that GEMINI_API_KEY and LLM_MODEL are initiliased"
                    "and knowledge base is ingested"
                )

    result = st.session_state.get("migration_result")
    if result is not None:
        st.divider()
        st.subheader("Postgres Conversion")
        if result.status == "completed":
            st.status("Conversion completed successfully")
        else:
            st.warning(
                f"Conversion completed with validation issues {result.attempts} conversion attempts"
            )

        st.code(result.converted_sql, language="sql")
        st.download_button(
            "Downloaded converted SQL",
            data=result.converted_sql,
            file_name="migration.sql",
            mime="text/sql",
        )

        if result.manual_review_required:
            st.warning("Manual review required")

        with st.expander("Detected oracle constructs", expanded=True):
            if result.detected_constructs:
                st.dataframe(
                    [
                        construct.model_dump(mode="json")
                        for construct in result.detected_constructs
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.write("No specific oracle constructs detected")

        with st.expander("Transformations"):
            if result.transformations:
                for item in result.transformations:
                    st.markdown(f"**{item.original} → {item.replacement}**")
                    st.write(item.explanation)
            else:
                st.write("No transformations were listed.")

        with st.expander("Validation"):
            st.write(
                "Checks: "
                + (", ".join(result.validation.checks_performed) or "none listed")
            )
            if result.validation.issues:
                for issue in result.validation.issues:
                    render = st.error if issue.severity.value == "error" else st.warning
                    render(f"{issue.check}: {issue.message}")
            else:
                st.success("No validation issues reported.")

        if result.warnings:
            with st.expander("Warnings / uncertain conversions"):
                for warning in result.warnings:
                    st.warning(warning)

        if result.suggested_tests:
            with st.expander("Suggested tests"):
                for test in result.suggested_tests:
                    st.markdown(f"- {test}")

        if result.knowledge_references:
            with st.expander("Retrieved migration guidance"):
                for reference in result.knowledge_references:
                    st.markdown(
                        f"**{reference.source} · {reference.section}** (score: {reference.score:.3f})"
                    )
                    st.write(reference.content)
