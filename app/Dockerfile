FROM python:3.12-alpine

WORKDIR /code

COPY ./requirements.txt /code/requirements.txt
RUN pip install --no-cache-dir --upgrade -r /code/requirements.txt

COPY ./main.py ./logging_setup.py /code/

# Run as an unprivileged user
RUN adduser -D -H appuser
USER appuser

EXPOSE 8000

# --no-access-log: our middleware writes one JSON line per request instead.
# --proxy-headers: trust X-Forwarded-For from nginx so "client" is the real IP.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", \
     "--no-access-log", "--proxy-headers", "--forwarded-allow-ips", "*"]
