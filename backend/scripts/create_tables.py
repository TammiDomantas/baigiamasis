import sys
from pathlib import Path

# make backend modules available to this script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import Base, engine
import models

Base.metadata.create_all(bind=engine)

print("Database tables created successfully!")
