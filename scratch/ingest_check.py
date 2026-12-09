from pathlib import Path
from docpilot.config import load_settings
from docpilot.db import connect
from docpilot.ingest import ingest

conn = connect(load_settings().database_url)

print(ingest(conn, Path("scratch/sample_docs")))
print(ingest(conn, Path("scratch/sample_docs")))