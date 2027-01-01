FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
ENV RAG_MODO_STAR_WARS_UNLIMITED=v2
COPY requirements-verificados.txt ./
RUN pip install --no-cache-dir -r requirements-verificados.txt \
    && useradd --create-home --uid 10001 agente
COPY --chown=agente:agente *.py tarifas.json ./
COPY --chown=agente:agente datos ./datos
COPY --chown=agente:agente assets ./assets
COPY --chown=agente:agente .streamlit/config.toml ./.streamlit/config.toml
RUN python -c "from publico_jc import instalar_cabecera; instalar_cabecera()"
RUN mkdir -p estado salidas resultados && chown -R agente:agente estado salidas resultados
USER agente
EXPOSE 8501
# El modo local permanece accesible solo dentro del contenedor por defecto.
ENTRYPOINT ["python", "/app/arranque_tcg.py"]
CMD ["streamlit", "run", "app.py", "--server.address=127.0.0.1", "--server.port=8501", "--server.headless=true"]
