FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
COPY static/ static/
RUN useradd --create-home editor && install -d -o editor /data
USER editor
ENV PYTHONUNBUFFERED=1 EDITOR_DATA=/data
VOLUME /data
EXPOSE 8080
CMD ["python", "app.py"]
