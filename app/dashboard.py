import streamlit as st

st.set_page_config(page_title="Startup Funding Dashboard", layout = "wide")

pages = [
    st.Page("home.py", title = "Home", default=True),
    st.Page("industries.py", title = "Industry Analysis"),
    st.Page("funding_trends.py", title = "Funding Trends"),
    st.Page("outcomes.py", title = "Outcome Analysis"),
    st.Page("correlation_dashboard.py", title = "Relationship & Peer Groups")
]

navigation = st.navigation(pages)
navigation.run()