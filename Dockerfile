FROM python:3.13-slim@sha256:8babce8949bb000dab731bfbba037feafc24364b72a509d4d7ef925dd4ac8fac

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin studyseat \
    && install -d -o studyseat -g studyseat /var/log/studyseat

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt

COPY studyseat/ ./studyseat/
USER studyseat
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --start-interval=2s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=4).close()"]

CMD ["python", "-m", "studyseat", "--container"]
