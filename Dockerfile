# Image for the API: Python 3.13, packages from uv.lock, one uvicorn process.
# Keys are not in the image: pass them at run time with  docker run --env-file .env

# start from a small Linux that already has Python 3.13
FROM python:3.13-slim

# create a normal (non-root) user, so the app does not run as admin
RUN useradd --create-home appuser

# make /project_dir the folder every command below runs in (like cd /project_dir)
WORKDIR /project_dir

# make appuser the owner of /project_dir, so the app can create logs/ and reports/ in it.
# done now, while /project_dir is still empty: doing it after the install would save a 2nd copy of all packages (+233 MB)
RUN chown appuser /project_dir

# copy only the package lists first, so Docker can skip the slow install below when only code changes
COPY pyproject.toml uv.lock ./

# copy uv (the package installer) from uv's official image; it stays in the image (about 43 MB)
COPY --from=ghcr.io/astral-sh/uv:0.7.20 /uv /bin/uv

# install the exact versions from uv.lock into /project_dir/.venv, without test tools
RUN uv sync --locked --no-dev

# copy the code last: when only code changes, Docker redoes just these 2 quick steps
COPY app ./app
COPY src ./src

# from here on, everything runs as the normal user, not root
USER appuser

# find programs in .venv first (like activating it), and print logs straight away
ENV PATH="/project_dir/.venv/bin:$PATH" PYTHONUNBUFFERED=1

# note for readers: the app listens on port 8000 (docker run -p is what opens it)
EXPOSE 8000

# start the API; 0.0.0.0 lets requests in from outside the container;
# one process only, because jobs are kept in memory (app/main.py)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
