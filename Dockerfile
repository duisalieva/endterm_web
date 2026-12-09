FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py auth_routes.py db.py seed.py claim_legacy.py ./
EXPOSE 5051
CMD ["python", "-u", "app.py"]
