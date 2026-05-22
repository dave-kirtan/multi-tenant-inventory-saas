FROM python:3.12
WORKDIR /backend
COPY ./requirements.txt ".requirements.txt"
RUN pip install --no-cache-dir --upgrade -r /backend/requirements.txt
COPY ./app ".app"
CMD ["fastapi", "run", "app/main.py", "--port", "80"]