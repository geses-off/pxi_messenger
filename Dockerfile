FROM python:3.12-slim
COPY requirements.txt /
RUN pip install -r requirements.txt
COPY app /code/app
WORKDIR /code/app
