import streamlit as st
from starlette.middleware import Middleware
from publico_jc import Portada

app = st.App("app.py", middleware=[Middleware(Portada)])
