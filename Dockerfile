FROM python:3.12-slim

WORKDIR /workspace

# Candidate image carries the instruction, the task declaration and
# the environment workspace only. Grading tests, solutions,
# checkpoints and verification artifacts stay outside this image.
COPY instruction.md task.yaml ./
COPY environment/ ./environment/

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

CMD ["python3", "environment/seed_grid_data.py"]
